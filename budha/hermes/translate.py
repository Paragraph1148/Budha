"""From gateway payloads to the glossary-level objects in events.py.

Pure functions. Field names come from Hermes' OpenRPC contract
(apps/shared/src/gateway-contract.openrpc.json at v1.0.2).
"""

from budha.hermes import events as ev

_OUTCOMES = {
    "complete": ev.Outcome.COMPLETE,
    "interrupted": ev.Outcome.STOPPED,
    "error": ev.Outcome.FAILED,
}

_CHOICES = {choice.value: choice for choice in ev.ApprovalChoice}


def turns_from_messages(messages: list[dict], running: bool = False) -> list[ev.TurnRecord]:
    """Group display rows into turns: each user row starts one."""
    turns: list[ev.TurnRecord] = []
    for row in messages:
        if row.get("row_kind", "message") != "message":
            continue  # compaction handoffs: not shown in 0.1
        role = row.get("role")
        if role == "user":
            display_kind = row.get("display_kind")
            if display_kind == "hidden":
                continue
            if display_kind:
                metadata = row.get("display_metadata") or {}
                text = metadata.get("display_text") or row.get("text") or ""
                turns.append(
                    ev.TurnRecord(message=text, automatic=True, outcome=ev.Outcome.COMPLETE)
                )
            else:
                turns.append(
                    ev.TurnRecord(message=row.get("text") or "", outcome=ev.Outcome.COMPLETE)
                )
        elif not turns:
            continue  # rows before the first message belong to no turn
        elif role == "assistant":
            turn = turns[-1]
            turn.reasoning = _join(turn.reasoning, row.get("reasoning"))
            turn.reply = _join(turn.reply, row.get("text"))
        elif role == "tool":
            turns[-1].tool_calls.append(
                ev.ToolCall(
                    id=row.get("tool_call_id") or "",
                    name=row.get("name") or "",
                    summary=row.get("context") or "",
                    finished=True,
                )
            )
    if running and turns:
        turns[-1].outcome = None
    return turns


def summaries_from_list(result: dict) -> list[ev.ConversationSummary]:
    return [
        ev.ConversationSummary(
            # Rows are keyed by session_id, the tip of the conversation's
            # compression lineage; resume takes it too.
            conversation_id=row["session_id"],
            title=row.get("title") or "",
            preview=row.get("preview") or "",
            last_active=row.get("last_active_at") or row.get("started_at") or 0.0,
        )
        for row in result.get("sessions") or []
        # A conversation nobody wrote in yet is clutter, unless it is starting.
        if row.get("message_count") or row.get("running")
    ]


def merge_pages(*summary_lists, next_cursor: str | None) -> ev.ConversationPage:
    """One page from several listings: each conversation once, newest first."""
    seen = {}
    for summaries in summary_lists:
        for summary in summaries:
            seen.setdefault(summary.conversation_id, summary)
    ordered = sorted(seen.values(), key=lambda s: s.last_active, reverse=True)
    return ev.ConversationPage(tuple(ordered), next_cursor)


def opened_from_resume(conversation_id: str, result: dict) -> ev.OpenedConversation:
    running = bool(result.get("running"))
    turns = turns_from_messages(result.get("messages") or [])
    inflight = result.get("inflight")
    if inflight:
        turns.append(
            ev.TurnRecord(
                message=inflight.get("user") or "",
                automatic=bool(inflight.get("display_kind")),
                reply=inflight.get("assistant") or "",
                outcome=None if running or inflight.get("streaming") else ev.Outcome.FAILED,
                error=inflight.get("error"),
            )
        )
    info = result.get("info") or {}
    open_requests = []
    for entry in result.get("open_requests") or []:
        request = request_from_frame(entry["id"], entry["method"], entry.get("params") or {})
        if request is not None:
            open_requests.append(request)
    return ev.OpenedConversation(
        conversation_id=conversation_id,
        title=info.get("title") or "",
        model=info.get("model") or "",
        provider=info.get("provider") or "",
        turns=turns,
        open_requests=open_requests,
    )


def models_from_options(result: dict) -> ev.ModelChoices:
    providers = []
    for provider in result.get("providers") or []:
        # Providers without credentials cannot run a turn; Hermes sets this
        # up from the terminal (`hermes model`), not from a chat client.
        if provider.get("authenticated") is False or not provider.get("models"):
            continue
        slug = provider["slug"]
        providers.append(
            ev.ProviderModels(
                name=provider.get("name") or slug,
                models=tuple(ev.ModelChoice(slug, model) for model in provider["models"]),
            )
        )
    current = None
    if result.get("model") and result.get("provider"):
        current = ev.ModelChoice(result["provider"], result["model"])
    return ev.ModelChoices(current=current, providers=tuple(providers))


def request_from_frame(frame_id: str, method: str, params: dict):
    """An Approval or Clarification for a gateway request, or None if Budha does not answer it."""
    if method == "approval":
        return approval_from_params(frame_id, params)
    if method == "clarify":
        return clarification_from_params(frame_id, params)
    return None


def approval_from_params(frame_id: str, params: dict) -> ev.Approval:
    try:
        kind = ev.ApprovalKind(params.get("kind") or "command")
    except ValueError:
        # A kind newer than Budha: still ask, showing Hermes' description.
        kind = ev.ApprovalKind.COMMAND
    offered = [_CHOICES[c] for c in params.get("choices") or ["once", "deny"] if c in _CHOICES]
    if params.get("allow_permanent") is False:
        offered = [c for c in offered if c is not ev.ApprovalChoice.ALWAYS_ALLOW]
    if params.get("allow_session") is False:
        offered = [c for c in offered if c is not ev.ApprovalChoice.ALLOW_FOR_CONVERSATION]
    if ev.ApprovalChoice.DENY not in offered:
        offered.append(ev.ApprovalChoice.DENY)  # denying is always possible
    return ev.Approval(
        request_id=frame_id,
        kind=kind,
        description=params.get("description") or "",
        command=params.get("command") or None,
        folder=params.get("path"),
        read_write=params.get("access") == "read_write",
        host=params.get("host"),
        choices=tuple(offered),
    )


def clarification_from_params(frame_id: str, params: dict) -> ev.Clarification:
    return ev.Clarification(
        request_id=frame_id,
        questions=tuple(
            ev.Question(
                id=q["qid"],
                text=q.get("question") or "",
                choices=tuple(q.get("choices") or ()),
                multiple=bool(q.get("multi_select")),
            )
            for q in params.get("questions") or []
        ),
    )


def event_from_payload(kind: str, payload: dict):
    """The glossary event for one gateway event, or None for events 0.1 does not show."""
    match kind:
        case "message.start":
            display_kind = payload.get("display_kind")
            if display_kind == "hidden":
                return ev.TurnStarted(automatic=True)
            if display_kind:
                return ev.TurnStarted(message=payload.get("display_text") or "", automatic=True)
            return ev.TurnStarted(message=payload.get("text"))
        # reasoning.available is the whole block from providers that do not
        # stream, so it never follows deltas for the same reasoning.
        case "reasoning.delta" | "reasoning.available" | "thinking.delta":
            return ev.ReasoningChunk(payload.get("text") or "") if payload.get("text") else None
        case "message.delta":
            return ev.ReplyChunk(payload["text"]) if payload.get("text") else None
        case "message.interim":
            if payload.get("already_streamed") or not payload.get("text"):
                return None
            return ev.ReplyChunk(payload["text"])
        case "tool.start":
            return ev.ToolCallStarted(
                ev.ToolCall(
                    id=payload["tool_id"],
                    name=payload.get("name") or "",
                    summary=payload.get("context") or payload.get("preview") or "",
                )
            )
        case "tool.complete":
            result = payload.get("result")
            failed = isinstance(result, dict) and bool(result.get("error"))
            text = payload.get("result_text") or payload.get("summary")
            return ev.ToolCallFinished(payload["tool_id"], result=text, failed=failed)
        case "message.complete":
            outcome = _OUTCOMES.get(payload.get("status") or "complete", ev.Outcome.COMPLETE)
            error = payload.get("error") or payload.get("failure_reason")
            return ev.TurnFinished(
                outcome,
                reply=payload.get("text") or None,
                error=error if outcome is ev.Outcome.FAILED else None,
            )
        case "session.title":
            return ev.Retitled(payload.get("title") or "")
        case "error":
            return ev.ConversationFailed(payload.get("message") or "")
    return None


def _join(existing: str, more: str | None) -> str:
    if not more:
        return existing
    return f"{existing}\n\n{more}" if existing else more

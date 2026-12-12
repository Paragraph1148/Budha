"""Hermes: opening conversations and reporting what happens in them, in glossary terms."""

import pytest

from budha.hermes import events as ev
from budha.hermes.rpc import Failure
from tests.fakes import Harness

STORED = "20261212_101500_abcd"
LIVE = "live-7"

HISTORY = [
    {"role": "user", "text": "What's in my project folder?", "row_id": 1},
    {"role": "assistant", "reasoning": "I should list it.", "row_id": 2},
    {
        "role": "tool",
        "name": "terminal",
        "context": "ls ~/project",
        "tool_call_id": "call_1",
        "args": {"command": "ls ~/project"},
    },
    {
        "role": "assistant",
        "reasoning": "Now answer.",
        "text": "A README and a docs folder.",
        "row_id": 3,
    },
    {"role": "user", "display_kind": "hidden", "text": "internal scaffolding", "row_id": 4},
    {
        "role": "user",
        "display_kind": "process_complete",
        "text": "raw",
        "display_metadata": {"display_text": "Background job finished"},
        "row_id": 5,
    },
    {"role": "assistant", "text": "Your job is done.", "row_id": 6},
]


def resume_result(**extra):
    result = {
        "session_id": LIVE,
        "stored_session_id": STORED,
        "message_count": len(HISTORY),
        "messages": HISTORY,
        "info": {"model": "claude-opus-5-5", "provider": "anthropic", "title": "Project folder"},
    }
    result.update(extra)
    return result


@pytest.fixture
def harness():
    harness = Harness()
    harness.connect()
    return harness


def open_conversation(harness, **extra):
    opened = []
    harness.hermes.open_conversation(STORED, opened.append)
    harness.transport.reply("session.resume", resume_result(**extra))
    harness.scheduler.run()
    return opened[0]


def events(harness):
    return [event for conversation_id, event in harness.events if conversation_id == STORED]


def test_opening_resumes_the_stored_conversation(harness):
    harness.hermes.open_conversation(STORED, lambda result: None)

    request = harness.transport.last_request("session.resume")
    assert request["params"]["session_id"] == STORED


def test_history_becomes_turns(harness):
    opened = open_conversation(harness)

    assert opened.conversation_id == STORED
    assert opened.title == "Project folder"
    assert opened.model == "claude-opus-5-5"
    first, second = opened.turns
    assert first.message == "What's in my project folder?"
    assert first.reasoning == "I should list it.\n\nNow answer."
    assert [(t.name, t.summary) for t in first.tool_calls] == [("terminal", "ls ~/project")]
    assert first.reply == "A README and a docs folder."
    assert first.outcome is ev.Outcome.COMPLETE
    assert second.message == "Background job finished"
    assert second.automatic
    assert second.reply == "Your job is done."


def test_a_running_turn_comes_back_from_inflight(harness):
    opened = open_conversation(
        harness,
        running=True,
        inflight={"user": "Keep going", "assistant": "Half of the", "streaming": True},
    )

    last = opened.turns[-1]
    assert last.message == "Keep going"
    assert last.reply == "Half of the"
    assert last.outcome is None


def test_an_open_approval_comes_back_with_the_conversation(harness):
    opened = open_conversation(
        harness,
        open_requests=[
            {
                "id": "srq-3",
                "method": "approval",
                "params": {
                    "session_id": LIVE,
                    "request_id": "a1",
                    "command": "rm -rf build",
                    "kind": "command",
                    "choices": ["once", "session", "deny"],
                },
            }
        ],
    )

    (approval,) = opened.open_requests
    assert approval.command == "rm -rf build"
    harness.hermes.answer_approval(approval, ev.ApprovalChoice.ALLOW_ONCE)
    assert harness.transport.sent[-1] == {
        "jsonrpc": "2.0",
        "id": "srq-3",
        "result": {"choice": "once"},
    }


def test_a_turn_streams_as_glossary_events(harness):
    open_conversation(harness)
    t = harness.transport

    t.event("message.start", {"text": "Run the tests"}, session_id=LIVE)
    t.event("reasoning.delta", {"text": "Let me "}, session_id=LIVE)
    t.event(
        "tool.start", {"tool_id": "c2", "name": "terminal", "context": "pytest -q"}, session_id=LIVE
    )
    t.event(
        "tool.complete",
        {"tool_id": "c2", "name": "terminal", "result_text": "3 passed"},
        session_id=LIVE,
    )
    t.event("message.delta", {"text": "All "}, session_id=LIVE)
    t.event("message.delta", {"text": None}, session_id=LIVE)  # a segment boundary carries no text
    t.event("message.complete", {"text": "All three pass.", "status": "complete"}, session_id=LIVE)
    harness.scheduler.run()

    assert events(harness) == [
        ev.TurnStarted(message="Run the tests"),
        ev.ReasoningChunk("Let me "),
        ev.ToolCallStarted(ev.ToolCall(id="c2", name="terminal", summary="pytest -q")),
        ev.ToolCallFinished("c2", result="3 passed"),
        ev.ReplyChunk("All "),
        ev.TurnFinished(ev.Outcome.COMPLETE, reply="All three pass."),
    ]


def test_interrupted_and_failed_turns_say_so(harness):
    open_conversation(harness)

    harness.transport.event("message.complete", {"status": "interrupted"}, session_id=LIVE)
    harness.transport.event(
        "message.complete", {"status": "error", "error": "rate limited"}, session_id=LIVE
    )
    harness.scheduler.run()

    assert events(harness) == [
        ev.TurnFinished(ev.Outcome.STOPPED),
        ev.TurnFinished(ev.Outcome.FAILED, error="rate limited"),
    ]


def test_interim_text_not_already_streamed_is_part_of_the_reply(harness):
    open_conversation(harness)

    harness.transport.event(
        "message.interim", {"text": "Checking.", "already_streamed": False}, session_id=LIVE
    )
    harness.transport.event(
        "message.interim", {"text": "Seen.", "already_streamed": True}, session_id=LIVE
    )
    harness.scheduler.run()

    assert events(harness) == [ev.ReplyChunk("Checking.")]


def test_events_for_conversations_not_opened_here_are_ignored(harness):
    open_conversation(harness)

    harness.transport.event("message.delta", {"text": "elsewhere"}, session_id="someone-else")
    harness.scheduler.run()

    assert events(harness) == []
    assert harness.events == []


def test_retitling_and_session_errors_are_reported(harness):
    open_conversation(harness)

    harness.transport.event(
        "session.title", {"session_id": STORED, "title": "Tests"}, session_id=STORED
    )
    harness.transport.event("error", {"message": "model switch failed"}, session_id=LIVE)
    harness.scheduler.run()

    assert events(harness) == [ev.Retitled("Tests"), ev.ConversationFailed("model switch failed")]


def test_an_approval_request_is_reported_and_answered(harness):
    open_conversation(harness)

    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": "srq-9",
            "method": "approval",
            "params": {
                "session_id": LIVE,
                "request_id": "a9",
                "kind": "access",
                "path": "/home/user/Documents",
                "access": "read_write",
                "description": "Write the report",
                "choices": ["once", "session", "always", "deny"],
                "allow_permanent": True,
            },
        }
    )
    harness.scheduler.run()

    (requested,) = events(harness)
    approval = requested.approval
    assert approval.kind is ev.ApprovalKind.FOLDER
    assert approval.folder == "/home/user/Documents"
    assert approval.read_write
    assert ev.ApprovalChoice.ALWAYS_ALLOW in approval.choices

    harness.hermes.answer_approval(approval, ev.ApprovalChoice.ALLOW_FOR_CONVERSATION)
    assert harness.transport.sent[-1] == {
        "jsonrpc": "2.0",
        "id": "srq-9",
        "result": {"choice": "session"},
    }


def test_always_allow_is_offered_only_when_hermes_permits_it(harness):
    open_conversation(harness)

    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": "srq-1",
            "method": "approval",
            "params": {
                "session_id": LIVE,
                "request_id": "a1",
                "kind": "network",
                "host": "example.com",
                "choices": ["once", "session", "always", "deny"],
                "allow_permanent": False,
            },
        }
    )
    harness.scheduler.run()

    approval = events(harness)[0].approval
    assert approval.host == "example.com"
    assert ev.ApprovalChoice.ALWAYS_ALLOW not in approval.choices


def test_a_clarification_is_reported_answered_or_skipped(harness):
    open_conversation(harness)
    question = {"qid": "q1", "question": "Which branch?", "choices": ["main", "dev"]}

    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": "srq-4",
            "method": "clarify",
            "params": {"session_id": LIVE, "questions": [question]},
        }
    )
    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": "srq-5",
            "method": "clarify",
            "params": {"session_id": LIVE, "questions": [question]},
        }
    )
    harness.scheduler.run()

    first, second = (e.clarification for e in events(harness))
    assert first.questions == (ev.Question("q1", "Which branch?", ("main", "dev")),)
    harness.hermes.answer_clarification(first, {"q1": "dev"})
    assert harness.transport.sent[-1]["result"] == {"answers": {"q1": "dev"}}
    harness.hermes.answer_clarification(second, None)
    assert harness.transport.sent[-1]["result"] == {}


def test_withdrawn_requests_are_reported(harness):
    open_conversation(harness)
    for frame_id, approval_id in (("srq-1", "a1"), ("srq-2", "a2")):
        harness.transport.push(
            {
                "jsonrpc": "2.0",
                "id": frame_id,
                "method": "approval",
                "params": {
                    "session_id": LIVE,
                    "request_id": approval_id,
                    "command": "make",
                    "kind": "command",
                },
            }
        )

    harness.transport.event(
        "request.cancel",
        {"id": "srq-1", "method": "approval", "reason": "timeout"},
        session_id=LIVE,
    )
    harness.transport.event(
        "approval.cancelled",
        {
            "session_id": LIVE,
            "stored_session_id": STORED,
            "reason": "interrupt",
            "cancelled_count": 1,
            "request_ids": ["a2"],
        },
        session_id=LIVE,
    )
    harness.scheduler.run()

    assert events(harness)[2:] == [
        ev.RequestWithdrawn("srq-1", "timeout"),
        ev.RequestWithdrawn("srq-2", "interrupt"),
    ]


def test_calls_fail_at_once_when_not_connected():
    harness = Harness()
    results = []

    harness.hermes.open_conversation(STORED, results.append)
    harness.scheduler.run()

    assert results == [Failure("not connected")]


def row(session_id, last_active, title="", preview=None, message_count=4, running=False):
    return {
        "id": "root-" + session_id,
        "session_id": session_id,
        "title": title,
        "preview": preview,
        "last_active_at": last_active,
        "message_count": message_count,
        "running": running,
    }


def test_the_first_page_merges_live_and_stored_conversations_newest_first(harness):
    pages = []

    harness.hermes.list_conversations(None, pages.append)
    live, stored = [f for f in harness.transport.sent if f.get("method") == "session.list"]
    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": live["id"],
            "result": {
                "scope": "live",
                "sessions": [
                    row("new-1", 300.0, title="Made in Budha"),
                    row("both-1", 200.0, title="Fix tests"),
                ],
            },
        }
    )
    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": stored["id"],
            "result": {
                "scope": "stored",
                "next_cursor": "c2",
                "sessions": [
                    row("both-1", 200.0, title="Fix tests"),
                    row("old-1", 100.0, preview="My tests fail"),
                ],
            },
        }
    )
    harness.scheduler.run()

    # New conversations are in the live scope only; older history in the stored scope.
    assert "scope" not in live["params"]
    assert live["params"]["picker"] is True
    assert stored["params"]["scope"] == "stored"
    (page,) = pages
    assert [c.conversation_id for c in page.conversations] == ["new-1", "both-1", "old-1"]
    assert page.next_cursor == "c2"
    old = page.conversations[2]
    assert (old.title, old.preview, old.last_active) == ("", "My tests fail", 100.0)


def test_empty_conversations_are_not_listed(harness):
    pages = []

    harness.hermes.list_conversations("c2", pages.append)
    harness.transport.reply(
        "session.list",
        {
            "scope": "stored",
            "next_cursor": None,
            "sessions": [
                row("empty", 50.0, message_count=0),
                row("starting", 40.0, message_count=0, running=True),
                row("used", 30.0),
            ],
        },
    )
    harness.scheduler.run()

    assert [c.conversation_id for c in pages[0].conversations] == ["starting", "used"]


def test_later_pages_come_from_the_stored_scope_by_cursor(harness):
    harness.hermes.list_conversations("c2", lambda page: None)

    request = harness.transport.last_request("session.list")
    assert request["params"]["cursor"] == "c2"
    assert request["params"]["scope"] == "stored"
    assert len([f for f in harness.transport.sent if f.get("method") == "session.list"]) == 1


def test_a_new_conversation_is_created_as_budha(harness):
    created = []

    harness.hermes.create_conversation(None, created.append)
    request = harness.transport.last_request("session.create")
    harness.transport.reply(
        "session.create",
        {
            "session_id": "live-9",
            "stored_session_id": "stored-9",
            "message_count": 0,
            "messages": [],
            "info": {},
        },
    )
    harness.scheduler.run()

    assert request["params"]["source"] == "gui"
    assert request["params"]["client"]["name"] == "budha"
    assert created == ["stored-9"]


def test_messages_and_stops_go_to_the_live_session(harness):
    harness.hermes.create_conversation(None, lambda result: None)
    harness.transport.reply(
        "session.create",
        {
            "session_id": "live-9",
            "stored_session_id": "stored-9",
            "message_count": 0,
            "messages": [],
            "info": {},
        },
    )
    harness.scheduler.run()
    sent = []

    harness.hermes.send_message("stored-9", "Run the tests", sent.append)
    submit = harness.transport.last_request("prompt.submit")
    harness.transport.reply("prompt.submit", {"status": "streaming"})
    harness.hermes.stop_turn("stored-9")
    harness.scheduler.run()

    # The gateway refuses a submit without a submission_id (its idempotency key).
    assert submit["params"]["session_id"] == "live-9"
    assert submit["params"]["text"] == "Run the tests"
    assert submit["params"]["submission_id"]
    assert sent == [None]
    assert harness.transport.last_request("session.interrupt")["params"] == {"session_id": "live-9"}


def test_events_of_a_created_conversation_are_reported(harness):
    harness.hermes.create_conversation(None, lambda result: None)
    harness.transport.reply(
        "session.create",
        {
            "session_id": "live-9",
            "stored_session_id": "stored-9",
            "message_count": 0,
            "messages": [],
            "info": {},
        },
    )
    harness.transport.event("message.delta", {"text": "Hi"}, session_id="live-9")
    harness.scheduler.run()

    assert harness.events == [("stored-9", ev.ReplyChunk("Hi"))]


def test_a_refused_message_reports_the_failure(harness):
    open_conversation(harness)
    sent = []

    harness.hermes.send_message(STORED, "Again", sent.append)
    harness.transport.reply_error("prompt.submit", 4009, "session busy")
    harness.scheduler.run()

    assert sent == [Failure("session busy", 4009)]


def test_each_message_gets_its_own_submission_id(harness):
    open_conversation(harness)

    harness.hermes.send_message(STORED, "One", lambda result: None)
    first = harness.transport.last_request("prompt.submit")["params"]["submission_id"]
    harness.hermes.send_message(STORED, "Two", lambda result: None)
    second = harness.transport.last_request("prompt.submit")["params"]["submission_id"]

    assert first != second


OPTIONS = {
    "model": "claude-opus-5-5",
    "provider": "anthropic",
    "providers": [
        {
            "slug": "anthropic",
            "name": "Anthropic",
            "models": ["claude-opus-5-5", "claude-sonnet-5-5"],
            "authenticated": True,
            "is_current": True,
        },
        {"slug": "openrouter", "name": "OpenRouter", "models": ["nousresearch/hermes-4-405b"]},
        {"slug": "openai", "name": "OpenAI", "models": ["gpt-6"], "authenticated": False},
        {"slug": "empty", "name": "Nothing", "models": []},
    ],
}


def test_models_are_listed_by_provider_with_the_current_one(harness):
    choices = []

    harness.hermes.list_models(choices.append)
    harness.transport.reply("model.options", OPTIONS)
    harness.scheduler.run()

    (models,) = choices
    assert models.current == ev.ModelChoice("anthropic", "claude-opus-5-5")
    assert [(p.name, [m.model for m in p.models]) for p in models.providers] == [
        ("Anthropic", ["claude-opus-5-5", "claude-sonnet-5-5"]),
        ("OpenRouter", ["nousresearch/hermes-4-405b"]),
    ]


def test_choosing_a_model_switches_only_the_open_conversation(harness):
    open_conversation(harness)
    done = []

    harness.hermes.choose_model(
        STORED, ev.ModelChoice("openrouter", "nousresearch/hermes-4-405b"), done.append
    )
    request = harness.transport.last_request("command.dispatch")
    harness.transport.reply("command.dispatch", {"type": "exec", "output": "Switched"})
    harness.scheduler.run()

    # --session keeps the pick out of Hermes' config.yaml.
    assert request["params"] == {
        "name": "model",
        "arg": "openrouter:nousresearch/hermes-4-405b --session",
        "session_id": LIVE,
    }
    assert done == [None]


def test_a_new_conversation_starts_with_the_chosen_model(harness):
    harness.hermes.create_conversation(
        ev.ModelChoice("anthropic", "claude-sonnet-5-5"), lambda r: None
    )

    params = harness.transport.last_request("session.create")["params"]
    assert (params["provider"], params["model"]) == ("anthropic", "claude-sonnet-5-5")


def test_an_opened_conversation_knows_its_provider(harness):
    opened = open_conversation(harness)

    assert opened.model == "claude-opus-5-5"
    assert opened.provider == "anthropic"


def reconnect(harness):
    harness.transport.drop()
    harness.scheduler.advance(1)
    harness.transport.handshake()
    harness.scheduler.run()


def test_after_a_reconnect_open_conversations_catch_up(harness):
    open_conversation(harness)

    reconnect(harness)
    request = harness.transport.last_request("session.resume")
    harness.transport.reply(
        "session.resume",
        resume_result(
            running=True, inflight={"user": "Keep going", "assistant": "More", "streaming": True}
        ),
    )
    harness.scheduler.run()

    assert request["params"]["session_id"] == STORED
    (resynced,) = events(harness)
    assert isinstance(resynced, ev.Resynced)
    assert resynced.opened.turns[-1].reply == "More"


def test_a_request_still_open_after_a_reconnect_can_be_answered(harness):
    open_conversation(harness)

    reconnect(harness)
    harness.transport.reply(
        "session.resume",
        resume_result(
            running=True,
            open_requests=[
                {
                    "id": "srq-5",
                    "method": "approval",
                    "params": {
                        "session_id": LIVE,
                        "request_id": "a5",
                        "command": "make",
                        "kind": "command",
                    },
                }
            ],
        ),
    )
    harness.scheduler.run()

    approval = events(harness)[0].opened.open_requests[0]
    harness.hermes.answer_approval(approval, ev.ApprovalChoice.DENY)
    assert harness.transport.sent[-1] == {
        "jsonrpc": "2.0",
        "id": "srq-5",
        "result": {"choice": "deny"},
    }


def test_a_closed_conversation_is_not_resumed_and_its_events_are_ignored(harness):
    open_conversation(harness)

    harness.hermes.close_conversation(STORED)
    harness.transport.event("message.delta", {"text": "late"}, session_id=LIVE)
    reconnect(harness)

    assert events(harness) == []
    assert not [f for f in harness.transport.sent if f.get("method") == "session.resume"]


def test_an_approval_of_a_kind_budha_does_not_know_can_still_be_answered(harness):
    open_conversation(harness)

    harness.transport.push(
        {
            "jsonrpc": "2.0",
            "id": "srq-8",
            "method": "approval",
            "params": {
                "session_id": LIVE,
                "request_id": "a8",
                "kind": "teleport",
                "description": "Something new",
            },
        }
    )
    harness.scheduler.run()

    approval = events(harness)[0].approval
    assert approval.kind is ev.ApprovalKind.COMMAND
    assert approval.description == "Something new"

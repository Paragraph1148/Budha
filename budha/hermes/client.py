"""The Hermes client: Budha's one seam to Hermes (ADR 0001, docs/design/architecture.md)."""

import uuid
from enum import Enum, auto
from gettext import gettext as _

from budha.hermes import events as ev
from budha.hermes import rendezvous, translate
from budha.hermes.rpc import METHOD_NOT_FOUND, Failure, RpcConnection

__all__ = ["Failure", "Hermes", "Status"]

# Capabilities 0.1 relies on, from runtime.describe (docs/spec/0.1.md).
REQUIRED_CAPABILITIES = (
    "session-transcript-v1",
    "session-list-picker-v1",
    "session-list-cursor-v1",
)

RETRY_SECONDS = 3  # while no gateway runs
UPDATE_RETRY_SECONDS = 30  # while Hermes needs updating
BACKOFF_SECONDS = (1, 2, 4, 8, 15)  # after a dropped connection
RECONNECT_GRACE_SECONDS = 30  # how long a lost gateway shows as reconnecting


class Status(Enum):
    CONNECTING = auto()
    CONNECTED = auto()
    NO_GATEWAY = auto()
    NEEDS_UPDATE = auto()
    RECONNECTING = auto()


class Hermes:
    def __init__(
        self,
        on_status,
        on_event,
        *,
        home=None,
        find_gateway=rendezvous.find_gateway,
        transport_factory=None,
        scheduler=None,
        client_version="0.0.0",
    ):
        if transport_factory is None:
            from budha.hermes.transport import SoupTransport as transport_factory
        if scheduler is None:
            from budha.hermes.scheduling import GLibScheduler

            scheduler = GLibScheduler()
        self._on_status = on_status
        self._on_event = on_event
        self._home = home or rendezvous.default_home()
        self._find_gateway = find_gateway
        self._transport_factory = transport_factory
        self._scheduler = scheduler
        self._client_version = client_version
        self._session_create = {}  # what runtime.describe says session.create accepts

        self._running = False
        self._attempt = 0  # bumps on every connection attempt; stale callbacks check it
        self._transport = None
        self._rpc = None
        self._connected = False
        self._ever_connected = False
        self._lost_at = None  # when a working connection dropped
        self._backoff = 0
        self._retry = None
        self._status = None

        # Conversations opened through this client, keyed by the stored id
        # callers use; the gateway's events name the live session id.
        self._opened: set[str] = set()
        self._live_to_stored: dict[str, str] = {}
        self._stored_to_live: dict[str, str] = {}
        # Open gateway requests: frame id -> (conversation id, respond).
        self._requests: dict[str, tuple[str, object]] = {}
        # Approvals also have their own id, which approval.cancelled uses.
        self._approval_frames: dict[str, str] = {}

    # Lifecycle

    def start(self) -> None:
        self._running = True
        self._connect()

    def retry(self) -> None:
        """Try to connect now rather than at the next scheduled attempt."""
        if self._running and not self._connected and self._transport is None:
            self._cancel_retry()
            self._connect()

    def stop(self) -> None:
        self._running = False
        self._attempt += 1
        self._cancel_retry()
        self._close_transport("stopped")

    # Conversations

    PAGE_SIZE = 50

    def list_conversations(self, cursor: str | None, done) -> None:
        """One page of conversations, newest first: done(ConversationPage | Failure).

        Pass the page's next_cursor to get the following page.
        """
        stored = {"scope": "stored", "picker": True, "limit": self.PAGE_SIZE}
        if cursor is not None:
            stored["cursor"] = cursor
            self._call(
                "session.list",
                stored,
                lambda result: done(
                    _map(
                        result,
                        lambda r: translate.merge_pages(
                            translate.summaries_from_list(r), next_cursor=r.get("next_cursor")
                        ),
                    )
                ),
            )
            return

        # Conversations started through the gateway are listed in the live
        # scope only, and older history in the stored one (Hermes' "Gateway
        # local sessions" guide), so the first page is both. Only the stored
        # scope pages.
        results = {}

        def arrived(scope, result):
            results[scope] = result
            if len(results) < 2:
                return
            failure = next((r for r in results.values() if isinstance(r, Failure)), None)
            if failure is not None:
                return done(failure)
            done(
                translate.merge_pages(
                    translate.summaries_from_list(results["live"]),
                    translate.summaries_from_list(results["stored"]),
                    next_cursor=results["stored"].get("next_cursor"),
                )
            )

        self._call(
            "session.list",
            {"picker": True, "limit": self.PAGE_SIZE},
            lambda result: arrived("live", result),
        )
        self._call("session.list", stored, lambda result: arrived("stored", result))

    def open_conversation(self, conversation_id: str, done) -> None:
        """Resume a stored conversation: done(OpenedConversation | Failure).

        From then on, its events arrive through on_event, until close_conversation.
        After a reconnect it is resumed again and reported as Resynced.
        """
        self._resume(conversation_id, done)

    def close_conversation(self, conversation_id: str) -> None:
        """Stop reporting a conversation's events; it is no longer shown."""
        self._opened.discard(conversation_id)
        for session_id in [k for k, v in self._live_to_stored.items() if v == conversation_id]:
            del self._live_to_stored[session_id]
        self._stored_to_live.pop(conversation_id, None)
        for frame_id in [f for f, entry in self._requests.items() if entry[0] == conversation_id]:
            del self._requests[frame_id]

    def _resume(self, conversation_id: str, done) -> None:
        def resumed(result):
            if isinstance(result, Failure):
                return done(result)
            self._track(conversation_id, result)
            opened = translate.opened_from_resume(conversation_id, result)
            for entry in result.get("open_requests") or []:
                self._remember_request(
                    conversation_id, entry["id"], entry["method"], entry.get("params") or {}
                )
            done(opened)

        self._call("session.resume", {"session_id": conversation_id}, resumed)

    def _catch_up(self) -> None:
        """After a reconnect: resume what is open, so nothing streamed meanwhile is lost."""
        for conversation_id in list(self._opened):

            def resynced(result, conversation_id=conversation_id):
                if not isinstance(result, Failure) and conversation_id in self._opened:
                    self._on_event(conversation_id, ev.Resynced(result))

            self._resume(conversation_id, resynced)

    def create_conversation(self, model, done) -> None:
        """Start a new conversation: done(conversation id | Failure). `model` may be None
        for the agent's default model."""
        params = {}
        # Labels and options only an owner that lists them accepts
        # (Hermes' integration guide, "session.create").
        if "gui" in self._session_create.get("sources", ["gui"]):
            params["source"] = "gui"
        if "client" in self._session_create.get("parameters", ["client"]):
            params["client"] = {"name": "budha", "version": self._client_version}
        if model is not None:
            params["model"], params["provider"] = model.model, model.provider

        def created(result):
            if isinstance(result, Failure):
                return done(result)
            conversation_id = result.get("stored_session_id") or result["session_id"]
            self._track(conversation_id, result)
            done(conversation_id)

        self._call("session.create", params, created)

    def send_message(self, conversation_id: str, text: str, done) -> None:
        """Send a message to an open conversation: done(None | Failure).

        The turn itself is reported through on_event.
        """
        session_id = self._stored_to_live.get(conversation_id)
        if session_id is None:
            self._scheduler.call_soon(done, Failure(_("the conversation is not open")))
            return
        # The submission id makes the submit idempotent: the gateway refuses
        # a submit without one (Hermes' "Gateway local sessions" guide).
        self._call(
            "prompt.submit",
            {"session_id": session_id, "submission_id": uuid.uuid4().hex, "text": text},
            lambda result: done(result if isinstance(result, Failure) else None),
        )

    def stop_turn(self, conversation_id: str) -> None:
        session_id = self._stored_to_live.get(conversation_id)
        if session_id is not None:
            self._call("session.interrupt", {"session_id": session_id}, lambda result: None)

    def list_models(self, done) -> None:
        """The models Hermes can use: done(ModelChoices | Failure)."""
        self._call(
            "model.options", {}, lambda result: done(_map(result, translate.models_from_options))
        )

    def choose_model(self, conversation_id: str, model, done) -> None:
        """Switch an open conversation to `model` from its next turn: done(None | Failure)."""
        session_id = self._stored_to_live.get(conversation_id)
        if session_id is None:
            self._scheduler.call_soon(done, Failure(_("the conversation is not open")))
            return
        # --session keeps the switch to this conversation, whatever Hermes'
        # persist_switch_by_default says (Hermes' slash-command reference).
        self._call(
            "command.dispatch",
            {
                "name": "model",
                "arg": f"{model.provider}:{model.model} --session",
                "session_id": session_id,
            },
            lambda result: done(result if isinstance(result, Failure) else None),
        )

    def answer_approval(self, approval: ev.Approval, choice: ev.ApprovalChoice) -> None:
        self._answer(approval.request_id, {"choice": choice.value})

    def answer_clarification(self, clarification: ev.Clarification, answers: dict | None) -> None:
        """Answer by question id, or pass None to skip the clarification."""
        self._answer(clarification.request_id, {} if answers is None else {"answers": answers})

    def _answer(self, request_id: str, result: dict) -> None:
        entry = self._requests.pop(request_id, None)
        if entry is not None:
            entry[1](result)

    def _call(self, method: str, params: dict, done) -> None:
        if not self._connected or self._rpc is None:
            self._scheduler.call_soon(done, Failure(_("not connected")))
            return
        self._rpc.request(method, params, done)

    def _track(self, conversation_id: str, result: dict) -> None:
        self._opened.add(conversation_id)
        for key in ("session_id", "stored_session_id"):
            if result.get(key):
                self._live_to_stored[result[key]] = conversation_id
        if result.get("session_id"):
            self._stored_to_live[conversation_id] = result["session_id"]

    def _conversation_for(self, session_id) -> str | None:
        if session_id in self._opened:
            return session_id
        return self._live_to_stored.get(session_id)

    def _remember_request(self, conversation_id, frame_id, method, params, respond=None):
        request = translate.request_from_frame(frame_id, method, params)
        if request is None:
            return None
        if respond is None:
            respond = self._rpc.responder(frame_id)
        self._requests[frame_id] = (conversation_id, respond)
        if method == "approval" and params.get("request_id"):
            self._approval_frames[params["request_id"]] = frame_id
        return request

    # Connecting

    def _connect(self) -> None:
        self._attempt += 1
        attempt = self._attempt
        if self._lost_at is None:
            self._set_status(Status.CONNECTING)
        self._scheduler.run_in_thread(
            lambda: self._find_gateway(self._home), lambda result: self._found(attempt, result)
        )

    def _found(self, attempt, result) -> None:
        if not self._running or attempt != self._attempt:
            return
        match result:
            case rendezvous.Grant():
                self._open(attempt, result)
            case rendezvous.TooOld():
                self._needs_update(_("Hermes is older than version 1.0"))
            case rendezvous.NoGateway():
                self._unavailable(None)
            case rendezvous.NotAttachable(message=message) | rendezvous.Refused(error=message):
                self._unavailable(message)

    def _open(self, attempt, grant) -> None:
        transport = self._transport_factory()
        self._transport = transport
        self._rpc = RpcConnection(transport.send, self._event, self._server_request)

        def if_current(callback):
            def guarded(*args):
                if self._running and attempt == self._attempt:
                    callback(*args)

            return guarded

        transport.open(
            grant,
            on_open=lambda: None,  # the gateway speaks first, with gateway.ready
            on_message=if_current(self._rpc.receive),
            on_closed=if_current(self._closed),
        )

    def _handshake(self) -> None:
        attempt = self._attempt

        def advertised(result):
            if attempt != self._attempt or isinstance(result, Failure):
                return self._handshake_failed(result)
            self._rpc.request("runtime.describe", {}, described)

        def described(result):
            if attempt != self._attempt or isinstance(result, Failure):
                return self._handshake_failed(result)
            missing = [c for c in REQUIRED_CAPABILITIES if c not in result.get("capabilities", [])]
            if missing:
                self._needs_update(_("Hermes lacks: {}").format(", ".join(missing)))
                return
            self._session_create = result.get("session_create") or {}
            reconnected = self._ever_connected
            self._connected = True
            self._ever_connected = True
            self._lost_at = None
            self._backoff = 0
            self._set_status(Status.CONNECTED)
            if reconnected:
                self._catch_up()

        # Without this call the gateway refuses every approval and
        # clarification for this connection (Hermes' integration guide).
        self._rpc.request("client.capabilities", {"server_requests": True}, advertised)

    def _handshake_failed(self, result) -> None:
        if isinstance(result, Failure):
            self._close_transport(result.message)
            self._schedule_reconnect()

    def _closed(self, reason) -> None:
        self._close_transport(reason)
        if self._ever_connected and self._lost_at is None:
            self._lost_at = self._scheduler.now()
        self._schedule_reconnect()

    def _unavailable(self, detail) -> None:
        if self._lost_at is not None:
            if self._scheduler.now() - self._lost_at < RECONNECT_GRACE_SECONDS:
                self._schedule_reconnect()
                return
            self._lost_at = None
        self._backoff = 0
        self._set_status(Status.NO_GATEWAY, detail)
        self._retry_in(RETRY_SECONDS)

    def _needs_update(self, reason) -> None:
        self._close_transport(reason)
        self._lost_at = None
        self._set_status(Status.NEEDS_UPDATE, reason)
        self._retry_in(UPDATE_RETRY_SECONDS)

    def _schedule_reconnect(self) -> None:
        if self._lost_at is not None:
            self._set_status(Status.RECONNECTING)
            delay = BACKOFF_SECONDS[min(self._backoff, len(BACKOFF_SECONDS) - 1)]
            self._backoff += 1
        else:
            delay = RETRY_SECONDS
        self._retry_in(delay)

    def _retry_in(self, seconds) -> None:
        self._cancel_retry()
        if self._running:
            self._retry = self._scheduler.call_later(seconds, self._connect)

    def _cancel_retry(self) -> None:
        if self._retry is not None:
            self._retry.cancel()
            self._retry = None

    def _close_transport(self, reason) -> None:
        self._attempt += 1
        self._connected = False
        transport, self._transport = self._transport, None
        rpc, self._rpc = self._rpc, None
        if transport is not None:
            transport.close()
        if rpc is not None:
            rpc.fail_all(reason)
        # Open requests belonged to that connection; a resume brings back
        # any that are still open.
        self._requests.clear()
        self._approval_frames.clear()

    def _set_status(self, status, detail=None) -> None:
        if (status, detail) != self._status:
            self._status = (status, detail)
            self._on_status(status, detail)

    # Frames from the gateway

    def _event(self, params) -> None:
        kind = params.get("type")
        if kind == "gateway.ready":
            self._handshake()
            return
        payload = params.get("payload") or {}
        conversation_id = self._conversation_for(params.get("session_id"))
        if conversation_id is None:
            return
        if kind == "request.cancel":
            self._withdraw(conversation_id, payload.get("id"), payload.get("reason") or "")
        elif kind == "approval.cancelled":
            for approval_id in payload.get("request_ids") or []:
                frame_id = self._approval_frames.pop(approval_id, None)
                self._withdraw(conversation_id, frame_id, payload.get("reason") or "")
        else:
            event = translate.event_from_payload(kind, payload)
            if event is not None:
                self._on_event(conversation_id, event)

    def _withdraw(self, conversation_id, frame_id, reason) -> None:
        if frame_id is not None and self._requests.pop(frame_id, None) is not None:
            self._on_event(conversation_id, ev.RequestWithdrawn(frame_id, reason))

    def _server_request(self, frame_id, method, params, respond) -> None:
        if method in ("approval", "clarify"):
            conversation_id = self._conversation_for(params.get("session_id"))
            if conversation_id is None:
                # Another window may be showing that conversation and can
                # answer; refusing here would refuse it for everyone.
                return
            request = self._remember_request(conversation_id, frame_id, method, params, respond)
            if isinstance(request, ev.Approval):
                self._on_event(conversation_id, ev.ApprovalRequested(request))
            else:
                self._on_event(conversation_id, ev.ClarificationRequested(request))
            return
        # Budha answers only what 0.1 supports (ADR 0005); anything else is
        # refused at once so the agent fails fast instead of waiting.
        respond(
            error=Failure(
                _("Budha does not support {method}").format(method=method), METHOD_NOT_FOUND
            )
        )


def _map(result, convert):
    return result if isinstance(result, Failure) else convert(result)

"""GTK-free state of one conversation (docs/design/architecture.md).

Built from an OpenedConversation and kept current by apply(event). Observers
learn which turn changed, not why, so widgets never interpret events.
"""

import dataclasses
from dataclasses import dataclass, field
from gettext import gettext as _

from budha.hermes import events as ev


@dataclass(eq=False)
class Turn:
    message: str
    automatic: bool = False
    reasoning: str = ""
    tool_calls: list[ev.ToolCall] = field(default_factory=list)
    reply: str = ""
    outcome: ev.Outcome | None = None  # None while running
    error: str | None = None
    approval: ev.Approval | None = None
    clarification: ev.Clarification | None = None
    notes: list[str] = field(default_factory=list)
    started: bool = True  # False for a message sent here that Hermes has not started yet

    @property
    def running(self) -> bool:
        return self.outcome is None

    @classmethod
    def from_record(cls, record: ev.TurnRecord) -> Turn:
        return cls(
            message=record.message,
            automatic=record.automatic,
            reasoning=record.reasoning,
            tool_calls=[dataclasses.replace(call) for call in record.tool_calls],
            reply=record.reply,
            outcome=record.outcome,
            error=record.error,
        )


class Conversation:
    def __init__(
        self,
        conversation_id: str | None = None,
        title: str = "",
        model: str = "",
        provider: str = "",
    ):
        self.conversation_id = conversation_id
        self.title = title
        self.model = model
        self.provider = provider
        self.turns: list[Turn] = []
        self._observers = []

    @classmethod
    def from_opened(cls, opened: ev.OpenedConversation) -> Conversation:
        conversation = cls()
        conversation._load(opened)
        return conversation

    @property
    def running(self) -> bool:
        return bool(self.turns) and self.turns[-1].running

    def connect(self, observer) -> None:
        """observer(change, turn=None), change being "turn-added", "turn-changed",
        "retitled" or "reset"."""
        self._observers.append(observer)

    def disconnect(self, observer) -> None:
        self._observers.remove(observer)

    def add_message(self, text: str) -> Turn:
        """Show a message the user just sent, before Hermes starts its turn."""
        turn = Turn(message=text, started=False)
        self._add(turn)
        return turn

    def answered(self, request_id: str) -> None:
        """The user answered an approval or clarification; take it off its turn."""
        for turn in self.turns:
            if self._drop_request(turn, request_id):
                self._notify("turn-changed", turn)

    def apply(self, event) -> None:
        match event:
            case ev.TurnStarted(message=message, automatic=automatic):
                last = self.turns[-1] if self.turns else None
                if last is not None and not last.started:
                    last.started = True
                else:
                    self._add(Turn(message=message or "", automatic=automatic))
            case ev.ReasoningChunk(text=text):
                self._change(lambda t: setattr(t, "reasoning", t.reasoning + text))
            case ev.ReplyChunk(text=text):
                self._change(lambda t: setattr(t, "reply", t.reply + text))
            case ev.ToolCallStarted(tool_call=call):
                self._change(lambda t: t.tool_calls.append(dataclasses.replace(call)))
            case ev.ToolCallFinished(tool_call_id=call_id, result=result, failed=failed):
                self._change(lambda t: self._finish_tool_call(t, call_id, result, failed))
            case ev.TurnFinished(outcome=outcome, reply=reply, error=error):
                self._change(lambda t: self._finish(t, outcome, reply, error))
            case ev.ApprovalRequested(approval=approval):
                self._change(lambda t: setattr(t, "approval", approval))
            case ev.ClarificationRequested(clarification=clarification):
                self._change(lambda t: setattr(t, "clarification", clarification))
            case ev.RequestWithdrawn(request_id=request_id, reason=reason):
                for turn in self.turns:
                    kind = self._drop_request(turn, request_id)
                    if kind:
                        turn.notes.append(self._withdrawn_note(kind, reason))
                        self._notify("turn-changed", turn)
            case ev.Retitled(title=title):
                self.title = title
                self._notify("retitled")
            case ev.ConversationFailed(message=message):
                if self.turns:
                    self.turns[-1].notes.append(message)
                    self._notify("turn-changed", self.turns[-1])
                else:
                    self._add(
                        Turn(message="", automatic=True, outcome=ev.Outcome.FAILED, notes=[message])
                    )
            case ev.Resynced(opened=opened):
                self._load(opened)
                self._notify("reset")

    # Internals

    def _load(self, opened: ev.OpenedConversation) -> None:
        self.conversation_id = opened.conversation_id
        self.title = opened.title
        self.model = opened.model
        self.provider = opened.provider
        self.turns = [Turn.from_record(record) for record in opened.turns]
        if self.turns and self.turns[-1].running:
            for request in opened.open_requests:
                if isinstance(request, ev.Approval):
                    self.turns[-1].approval = request
                else:
                    self.turns[-1].clarification = request

    def _current(self) -> Turn:
        """The running turn; events that arrive without one start an automatic turn."""
        if not self.running:
            self._add(Turn(message="", automatic=True))
        return self.turns[-1]

    def _change(self, update) -> None:
        turn = self._current()
        update(turn)
        self._notify("turn-changed", turn)

    def _add(self, turn: Turn) -> None:
        self.turns.append(turn)
        self._notify("turn-added", turn)

    @staticmethod
    def _finish_tool_call(turn, call_id, result, failed) -> None:
        for call in turn.tool_calls:
            if call.id == call_id:
                call.result, call.finished, call.failed = result, True, failed

    @staticmethod
    def _finish(turn, outcome, reply, error) -> None:
        turn.outcome = outcome
        turn.started = True
        turn.error = error
        # Hermes streams the reply; its final text repeats it or, for
        # providers that do not stream, is the only copy.
        if reply and not turn.reply:
            turn.reply = reply
        turn.approval = turn.clarification = None

    @staticmethod
    def _drop_request(turn, request_id) -> str | None:
        if turn.approval is not None and turn.approval.request_id == request_id:
            turn.approval = None
            return "approval"
        if turn.clarification is not None and turn.clarification.request_id == request_id:
            turn.clarification = None
            return "clarification"
        return None

    @staticmethod
    def _withdrawn_note(kind, reason) -> str:
        if kind == "approval":
            return _("The approval was withdrawn ({reason}).").format(reason=reason)
        return _("The question was withdrawn ({reason}).").format(reason=reason)

    def _notify(self, change, turn=None) -> None:
        for observer in self._observers:
            observer(change, turn)

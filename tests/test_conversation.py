"""Conversation: the turns of one conversation, kept up to date from Hermes' events."""

from budha.conversation import Conversation
from budha.hermes import events as ev


def opened(*turns, title="Tidy the repo", requests=()):
    return ev.OpenedConversation(
        conversation_id="c1",
        title=title,
        model="m",
        turns=list(turns),
        open_requests=list(requests),
    )


class Recorder:
    def __init__(self, conversation):
        self.changes = []
        conversation.connect(lambda change, turn=None: self.changes.append((change, turn)))


def approval(request_id="srq-1"):
    return ev.Approval(request_id=request_id, kind=ev.ApprovalKind.COMMAND, command="make")


def test_it_starts_from_the_opened_conversation():
    done = ev.TurnRecord("Hi", reply="Hello", outcome=ev.Outcome.COMPLETE)

    conversation = Conversation.from_opened(opened(done))

    assert conversation.title == "Tidy the repo"
    assert [t.message for t in conversation.turns] == ["Hi"]
    assert not conversation.running


def test_an_open_request_attaches_to_the_running_turn():
    running = ev.TurnRecord("Build it")

    conversation = Conversation.from_opened(opened(running, requests=[approval()]))

    assert conversation.running
    assert conversation.turns[-1].requests == [approval()]


def test_a_sent_message_shows_at_once_and_its_start_does_not_duplicate_it():
    conversation = Conversation()
    recorder = Recorder(conversation)

    turn = conversation.add_message("Run the tests")
    conversation.apply(ev.TurnStarted(message="Run the tests"))

    assert conversation.turns == [turn]
    assert turn.message == "Run the tests"
    assert conversation.running
    assert recorder.changes[0] == ("turn-added", turn)


def test_a_turn_started_elsewhere_is_added():
    conversation = Conversation.from_opened(opened())

    conversation.apply(ev.TurnStarted(message="From the terminal"))

    assert conversation.turns[-1].message == "From the terminal"


def test_streamed_parts_build_up_the_turn_and_notify_each_change():
    conversation = Conversation()
    turn = conversation.add_message("Go")
    recorder = Recorder(conversation)

    conversation.apply(ev.ReasoningChunk("Think"))
    conversation.apply(ev.ReasoningChunk("ing"))
    conversation.apply(ev.ToolCallStarted(ev.ToolCall(id="t1", name="terminal", summary="ls")))
    conversation.apply(ev.ToolCallFinished("t1", result="a b"))
    conversation.apply(ev.ReplyChunk("Done"))
    conversation.apply(ev.ReplyChunk("."))

    assert turn.reasoning == "Thinking"
    (call,) = turn.tool_calls
    assert (call.name, call.result, call.finished, call.failed) == ("terminal", "a b", True, False)
    assert turn.reply == "Done."
    assert recorder.changes == [("turn-changed", turn)] * 6


def test_the_full_reply_fills_in_when_nothing_was_streamed():
    conversation = Conversation()
    turn = conversation.add_message("Go")

    conversation.apply(ev.TurnFinished(ev.Outcome.COMPLETE, reply="All done."))

    assert turn.reply == "All done."
    assert turn.outcome is ev.Outcome.COMPLETE
    assert not conversation.running


def test_a_streamed_reply_is_kept_over_the_final_text():
    conversation = Conversation()
    turn = conversation.add_message("Go")
    conversation.apply(ev.ReplyChunk("Streamed text"))

    conversation.apply(ev.TurnFinished(ev.Outcome.COMPLETE, reply="Final segment"))

    assert turn.reply == "Streamed text"


def test_a_failed_turn_keeps_its_error_and_a_stopped_turn_its_partial_reply():
    conversation = Conversation()
    first = conversation.add_message("One")
    conversation.apply(ev.ReplyChunk("Half"))
    conversation.apply(ev.TurnFinished(ev.Outcome.STOPPED))
    second = conversation.add_message("Two")
    conversation.apply(ev.TurnFinished(ev.Outcome.FAILED, error="rate limited"))

    assert (first.outcome, first.reply) == (ev.Outcome.STOPPED, "Half")
    assert (second.outcome, second.error) == (ev.Outcome.FAILED, "rate limited")


def test_approvals_and_clarifications_attach_to_the_running_turn_until_answered():
    conversation = Conversation()
    turn = conversation.add_message("Go")
    clarification = ev.Clarification("srq-2", (ev.Question("q1", "Which?"),))

    conversation.apply(ev.ApprovalRequested(approval()))
    conversation.apply(ev.ClarificationRequested(clarification))
    assert turn.requests == [approval(), clarification]

    conversation.answered("srq-1")
    conversation.answered("srq-2")
    assert turn.requests == []


def test_a_withdrawn_request_disappears_and_leaves_a_note():
    conversation = Conversation()
    turn = conversation.add_message("Go")
    conversation.apply(ev.ApprovalRequested(approval()))

    conversation.apply(ev.RequestWithdrawn("srq-1", "timeout"))

    assert turn.requests == []
    assert turn.notes == ["The approval was withdrawn (timeout)."]


def test_retitling_notifies_observers():
    conversation = Conversation.from_opened(opened())
    recorder = Recorder(conversation)

    conversation.apply(ev.Retitled("Run tests"))

    assert conversation.title == "Run tests"
    assert recorder.changes == [("retitled", None)]


def test_a_conversation_failure_outside_a_turn_is_kept_as_a_note():
    conversation = Conversation.from_opened(
        opened(ev.TurnRecord("Hi", outcome=ev.Outcome.COMPLETE))
    )

    conversation.apply(ev.ConversationFailed("model switch failed"))

    assert conversation.turns[-1].notes == ["model switch failed"]


def test_a_resync_replaces_everything():
    conversation = Conversation()
    conversation.add_message("Go")
    recorder = Recorder(conversation)

    conversation.apply(
        ev.Resynced(opened(ev.TurnRecord("Go", reply="Done", outcome=ev.Outcome.COMPLETE)))
    )

    assert [t.reply for t in conversation.turns] == ["Done"]
    assert recorder.changes == [("reset", None)]


def test_a_disconnected_observer_hears_nothing_more():
    conversation = Conversation()
    changes = []
    observer = lambda change, turn=None: changes.append(change)  # noqa: E731
    conversation.connect(observer)

    conversation.disconnect(observer)
    conversation.add_message("Go")

    assert changes == []


def test_several_approvals_can_be_open_at_once():
    conversation = Conversation()
    turn = conversation.add_message("Go")

    conversation.apply(ev.ApprovalRequested(approval("srq-1")))
    conversation.apply(ev.ApprovalRequested(approval("srq-2")))
    conversation.answered("srq-1")

    assert turn.requests == [approval("srq-2")]


def test_a_withdrawal_without_a_reason_reads_cleanly():
    conversation = Conversation()
    turn = conversation.add_message("Go")
    conversation.apply(ev.ApprovalRequested(approval()))

    conversation.apply(ev.RequestWithdrawn("srq-1", ""))

    assert turn.notes == ["The approval was withdrawn."]

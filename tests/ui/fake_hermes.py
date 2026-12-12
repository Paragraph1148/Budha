"""A stand-in for budha.hermes.client.Hermes with canned conversations, for UI checks."""

from gi.repository import GLib

from budha.hermes import events as ev
from budha.hermes.client import Status

NOW = GLib.DateTime.new_now_local().to_unix()

SUMMARIES = [
    ev.ConversationSummary("c1", "Tidy the Budha repo", "What's in my project folder?", NOW - 600),
    ev.ConversationSummary("c2", "", "Find trains from Mumbai to Pune on Saturday", NOW - 3600),
    ev.ConversationSummary(
        "c3", "Why is pytest flaky?", "My tests fail one run in five", NOW - 90000
    ),
    ev.ConversationSummary("c4", "Summarise the GNOME HIG", "Header bar rules", NOW - 900000),
]

TURNS = [
    ev.TurnRecord(
        "What's in my Budha project folder?",
        reasoning="The user wants a listing. Reading a folder is safe.",
        tool_calls=[
            ev.ToolCall(
                "t1",
                "terminal",
                "ls ~/Personal-projects/Budha",
                finished=True,
                result="CHANGELOG.md  CLAUDE.md  COPYING  README.md  docs/",
            )
        ],
        reply="It has the licence, a README, a changelog, the agent instructions and a docs "
        "folder with three research notes. No code yet.",
        outcome=ev.Outcome.COMPLETE,
    ),
    ev.TurnRecord(
        "Background job finished",
        automatic=True,
        reply="Your build is done.",
        outcome=ev.Outcome.COMPLETE,
    ),
    ev.TurnRecord(
        "Run the tests",
        tool_calls=[
            ev.ToolCall("t2", "read_file", "README.md", finished=True, result="# Budha"),
            ev.ToolCall("t3", "terminal", "pytest -q", finished=True, result="no tests ran"),
        ],
        reply="There are no tests yet, which fits a project still in design.",
        outcome=ev.Outcome.COMPLETE,
    ),
]


class FakeHermes:
    def __init__(
        self, on_status, on_event, status=Status.CONNECTED, detail=None, client_version=None
    ):
        self.on_status, self.on_event = on_status, on_event
        self.status, self.detail = status, detail
        self.calls = []

    def start(self):
        GLib.idle_add(lambda: self.on_status(self.status, self.detail) and False)

    def stop(self):
        pass

    def retry(self):
        self.calls.append(("retry",))

    def list_conversations(self, cursor, done):
        self.calls.append(("list_conversations", cursor))
        GLib.idle_add(lambda: done(ev.ConversationPage(tuple(SUMMARIES), None)) and False)

    def open_conversation(self, conversation_id, done):
        self.calls.append(("open_conversation", conversation_id))
        opened = ev.OpenedConversation(
            conversation_id,
            "Tidy the Budha repo",
            "claude-opus-5-5",
            [ev.TurnRecord(**vars(t)) for t in TURNS],
        )
        GLib.idle_add(lambda: done(opened) and False)


def _later(ms, callback, *args):
    GLib.timeout_add(ms, lambda: callback(*args) and False)


def _create(self, model, done):
    self.calls.append(("create_conversation", model))
    _later(10, done, "new-1")


def _send(self, conversation_id, text, done):
    """Plays a short turn: reasoning, a tool call, then a streamed reply."""
    self.calls.append(("send_message", conversation_id, text))
    _later(10, done, None)
    script = [
        ev.TurnStarted(message=text),
        ev.ReasoningChunk("The user wants the tests run. "),
        ev.ToolCallStarted(ev.ToolCall("t9", "terminal", "pytest -q")),
        ev.ToolCallFinished("t9", result="98 passed in 0.10s"),
        ev.ReplyChunk("All 98 tests pass. "),
        ev.ReplyChunk("Nothing to fix."),
    ]
    if not getattr(self, "hold_turn", False):
        script.append(ev.TurnFinished(ev.Outcome.COMPLETE))
    for i, event in enumerate(script):
        _later(40 * (i + 1), self.on_event, conversation_id, event)


def _stop(self, conversation_id):
    self.calls.append(("stop_turn", conversation_id))
    _later(10, self.on_event, conversation_id, ev.TurnFinished(ev.Outcome.STOPPED))


FakeHermes.create_conversation = _create
FakeHermes.send_message = _send
FakeHermes.stop_turn = _stop

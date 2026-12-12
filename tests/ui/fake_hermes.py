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
            ev.ToolCall("t3", "terminal", "pytest -q"),
        ],
        reply="",
        outcome=None,
    ),
]


class FakeHermes:
    def __init__(self, on_status, on_event, status=Status.CONNECTED, detail=None):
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

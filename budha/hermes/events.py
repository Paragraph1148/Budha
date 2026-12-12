"""What the Hermes client reports about conversations, in the words of GLOSSARY.md.

None of these carry protocol names: the UI and the conversation model never
see JSON-RPC methods, session ids or raw payloads.
"""

from dataclasses import dataclass, field
from enum import Enum


class Outcome(Enum):
    """How a turn ended."""

    COMPLETE = "complete"
    STOPPED = "stopped"
    FAILED = "failed"


@dataclass
class ToolCall:
    id: str
    name: str
    summary: str = ""  # Hermes' short description, e.g. the command or path
    result: str | None = None
    finished: bool = False
    failed: bool = False


@dataclass
class TurnRecord:
    """A turn as Hermes has it: from history, or the one still running."""

    message: str
    automatic: bool = False  # started by Hermes itself, not typed by the user
    reasoning: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    reply: str = ""
    outcome: Outcome | None = None  # None while the turn is still running
    error: str | None = None


class ApprovalKind(Enum):
    COMMAND = "command"
    FOLDER = "access"
    NETWORK = "network"


class ApprovalChoice(Enum):
    DENY = "deny"
    ALLOW_ONCE = "once"
    ALLOW_FOR_CONVERSATION = "session"
    ALWAYS_ALLOW = "always"


@dataclass(frozen=True)
class Approval:
    request_id: str  # identifies the request when answering
    kind: ApprovalKind
    description: str = ""
    command: str | None = None
    folder: str | None = None
    read_write: bool = False
    host: str | None = None
    choices: tuple[ApprovalChoice, ...] = (ApprovalChoice.DENY, ApprovalChoice.ALLOW_ONCE)


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    choices: tuple[str, ...] = ()
    multiple: bool = False


@dataclass(frozen=True)
class Clarification:
    request_id: str
    questions: tuple[Question, ...]


@dataclass(frozen=True)
class ModelChoice:
    provider: str  # Hermes' provider slug, e.g. "anthropic"
    model: str


@dataclass(frozen=True)
class ProviderModels:
    name: str
    models: tuple[ModelChoice, ...]


@dataclass(frozen=True)
class ModelChoices:
    current: ModelChoice | None
    providers: tuple[ProviderModels, ...]


@dataclass(frozen=True)
class ConversationSummary:
    """A stored conversation as the sidebar lists it."""

    conversation_id: str
    title: str
    preview: str  # the start of its first message
    last_active: float  # seconds since the epoch


@dataclass(frozen=True)
class ConversationPage:
    conversations: tuple[ConversationSummary, ...]
    next_cursor: str | None  # None when there are no more


@dataclass
class OpenedConversation:
    conversation_id: str
    title: str
    model: str
    turns: list[TurnRecord]
    provider: str = ""
    open_requests: list[Approval | Clarification] = field(default_factory=list)


# Events, delivered as on_event(conversation_id, event).


@dataclass(frozen=True)
class TurnStarted:
    message: str | None = None  # set when the turn did not start from this window
    automatic: bool = False


@dataclass(frozen=True)
class ReasoningChunk:
    text: str


@dataclass(frozen=True)
class ReplyChunk:
    text: str


@dataclass(frozen=True)
class ToolCallStarted:
    tool_call: ToolCall


@dataclass(frozen=True)
class ToolCallFinished:
    tool_call_id: str
    result: str | None
    failed: bool = False


@dataclass(frozen=True)
class TurnFinished:
    outcome: Outcome
    reply: str | None = None  # the full reply, when Hermes sends it at the end
    error: str | None = None


@dataclass(frozen=True)
class ApprovalRequested:
    approval: Approval


@dataclass(frozen=True)
class ClarificationRequested:
    clarification: Clarification


@dataclass(frozen=True)
class RequestWithdrawn:
    request_id: str
    reason: str


@dataclass(frozen=True)
class Retitled:
    title: str


@dataclass(frozen=True)
class ConversationFailed:
    message: str


@dataclass(frozen=True)
class Resynced:
    """The conversation was reloaded after a reconnect; replace what is shown."""

    opened: OpenedConversation

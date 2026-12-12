# Architecture

Budha is three modules plus the application that wires them together. Words come from `GLOSSARY.md`. The decisions behind the design are in `docs/adr/`.

```
budha/
  hermes/        the Hermes client: all protocol knowledge lives here
  conversation/  GTK-free state for one conversation
  ui/            GTK widgets and Blueprint files
  application.py wires Hermes to the UI, actions and shortcuts
  main.py        entry point
```

Dependencies point one way: `ui` → `conversation` → `hermes`. Only `hermes` knows about JSON-RPC, sockets, `session_id` or `profile_id`. Only `ui` and `application.py` (the `Adw.Application`) import Gtk or Adw. `hermes` and `conversation` import only GLib, Gio and Soup, so their tests run without a display.

## hermes: the one seam to Hermes (ADR 0001)

A deep module. Its interface is the class `Hermes` plus a few plain data classes, all named in glossary terms.

```python
hermes = Hermes(on_status=..., on_event=..., client_version="0.1.0")
hermes.start()                       # find the gateway, connect, keep reconnecting
hermes.retry()                       # try now instead of at the next scheduled attempt
hermes.list_conversations(cursor, done)          # done(ConversationPage | Failure)
hermes.open_conversation(conversation_id, done)  # done(OpenedConversation | Failure)
hermes.close_conversation(conversation_id)       # stop reporting its events
hermes.create_conversation(model, done)          # done(conversation_id | Failure)
hermes.send_message(conversation_id, text, done) # done(None | Failure)
hermes.stop_turn(conversation_id)
hermes.list_models(done)                          # done(ModelChoices | Failure)
hermes.choose_model(conversation_id, model, done) # done(None | Failure)
hermes.answer_approval(approval, choice)
hermes.answer_clarification(clarification, answers | None)
hermes.stop()
```

What a caller must know:

- **Concurrency.** Every method returns at once. `done` and both listeners always run on the GLib main context, never re-entrantly inside the call that caused them. ADR 0003 explains the callback style.
- **Status.** `on_status` receives a `Status`:
  - `CONNECTING`
  - `CONNECTED`
  - `NO_GATEWAY`
  - `NEEDS_UPDATE`, with the reason
  - `RECONNECTING`

  Each status comes with an optional detail text: Hermes' reason for a refusal, or the missing capabilities. A dropped connection shows as `RECONNECTING` for up to 30 seconds before it becomes `NO_GATEWAY`. `Hermes` keeps trying to connect on its own until `stop()`. Calls made while not `CONNECTED` fail at once with `Failure("not connected")`.
- **Events.** `on_event(conversation_id, event)` reports what happens in a conversation:
  - `TurnStarted`
  - `ReasoningChunk`
  - `ToolCallStarted`
  - `ToolCallFinished`
  - `ReplyChunk`
  - `TurnFinished(outcome, error)`
  - `ApprovalRequested`
  - `ClarificationRequested`
  - `RequestWithdrawn`
  - `Retitled`
  - `ConversationFailed`

  Events arrive only for conversations opened or created through this `Hermes`, until `close_conversation`. After a reconnect, open conversations are resumed without the caller doing anything. The resumed state arrives as a `Resynced(OpenedConversation)` event.
- **Identity.** A `conversation_id` is Hermes' stored session id, which stays the same across resumes. The live session id the gateway uses is kept internal.
- **Failures.** Every `done` gets either its result or a `Failure` (importable from `budha.hermes.client`). Callers check with `isinstance(result, Failure)`.
- **Listing.** The first page of `list_conversations` merges the gateway's live scope (conversations started through the gateway) with the first page of its stored scope (older history). Later pages come from the stored scope only. Conversations without messages are left out.

Hidden behind that interface:

- **`rendezvous`** finds the control socket under `$HERMES_HOME` (or `~/.hermes`) and applies the contract's ownership and mode checks and its pointer-file fallback. It sends `resolve-profile`, then `session-ticket`. It is blocking but local and bounded by timeouts, so it runs on a worker thread. Tests use Hermes' published vectors and a fake socket server.
- **`rpc`** handles JSON-RPC 2.0 framing: matching request ids, passing on notifications, and answering server requests (`approval` and `clarify` go upward, everything else gets `-32601`).
- **`translate`** turns protocol frames into glossary events, and transcript or resume rows into `TurnRecord`s. It is pure functions, tested with recorded frames.
- **The handshake:** on `gateway.ready`, Budha calls `client.capabilities {server_requests: true}`, then `runtime.describe`, checks the required capabilities, and reports `CONNECTED`.
- **`transport`** is an internal seam, with two adapters: `SoupTransport` (libsoup WebSocket, no `Origin` header, checks the selected subprotocol) and `FakeTransport` (scripted frames, for tests).
- **`find_gateway`** is the second internal seam. In production it is `rendezvous.find_gateway`; tests pass a stand-in that returns queued results, so they need no socket.
- **`scheduling`** runs callbacks: on the GLib main context in production, by hand in tests.

`Hermes` takes all three as optional constructor arguments. Production uses the defaults, and tests pass fakes from `tests/fakes.py`.

## conversation: GTK-free state

`Conversation` holds the turns of one conversation. Each `Turn` has its message, reasoning text, tool calls in order, reply text, outcome, and any open `Approval` or `Clarification`. It is built from an `OpenedConversation` and updated by `apply(event)`. Each turn holds its open approvals and clarifications in order, since several can be open at once. Observers are called as `observer(change, turn)`, where `change` is one of `"turn-added"`, `"turn-changed"`, `"retitled"` or `"reset"`. A widget redraws the part of a turn that changed, so it never interprets events itself.

Deletion test: without this module, every widget would rebuild turns from events, and the reconnect and resume logic would be spread across the UI.

## ui: GTK

The widgets follow the layout in `docs/spec/0.1.md`. Each widget class has a Blueprint template under `budha/ui/`. The window owns one `Conversation` for the open conversation and swaps it on selection. Widgets call `Hermes` only through the application's actions and the few callbacks passed down to them, so they can be shown in isolation with fake data.

## Testing

- `hermes` and `conversation`: pytest, through their interfaces, using `FakeTransport` and a manual scheduler. These cover most of the behaviour.
- `ui`: a few smoke tests that build the window headless (under `mutter --headless`) with a fake `Hermes`.
- Data files: `meson test` validates the desktop file, MetaInfo and schema.
- End to end: one manual check against a real Hermes gateway before the release.

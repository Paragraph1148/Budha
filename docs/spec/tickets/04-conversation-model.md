# 04: Conversation model

Milestone 0.1.0. Spec items 6 and 9–15.

This is GTK-free state for one conversation: a list of turns, each with its message, reasoning, tool calls, reply, status, and any open approval or clarification.

- Build it from stored transcript rows (`session.transcript`), from `session.resume` (history, `inflight` and `open_requests`), and from live events: `message.start`, `message.delta`, `message.complete`, `reasoning.delta` and `reasoning.available`, `tool.start` and `tool.complete`, `request.cancel`, `approval.cancelled`, `session.title` and `error`.
- Notify observers of changes in glossary terms, so the UI never sees protocol names.

All of it is unit-tested with recorded event sequences.

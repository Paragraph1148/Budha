# 06: Composer and streaming turns

Milestone 0.1.0. Spec items 9–12.

- The composer sends with Enter, and Shift+Enter adds a new line. A new conversation is created on its first message (`session.create`, source `gui`, client `budha`).
- The turn widget shows the streamed reasoning expander, tool call rows and the reply.
- **Send** turns into **Stop** while a turn runs (`session.interrupt`).
- Errors show in the transcript.

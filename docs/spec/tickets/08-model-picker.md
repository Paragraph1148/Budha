# 08: Model picker

Milestone 0.1.0. Spec item 17.

- The header-bar menu lists `model.options`, grouped by provider, with the current model checked.
- For a new conversation the choice is passed to `session.create`. For an open one it applies from the next turn, through the gateway's model command.
- The header subtitle shows the current model.

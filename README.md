# Budha

A GNOME app for [Hermes Agent](https://github.com/NousResearch/hermes-agent).

Budha (बुध) is the Sanskrit name for Mercury. Hermes, his Greek counterpart, is
the messenger of the gods.

![A conversation in Budha](data/screenshots/conversation.png)

Budha is a window onto the Hermes Agent running on your computer. It lists your
conversations, streams the agent's reasoning, tool calls and replies, asks you
before the agent runs a command or uses a folder or the network, and lets you
pick the model.

## Requirements

- Hermes Agent 1.0 or newer, installed, with its gateway running
  (`hermes gateway start`).
- GNOME 51: GTK 4.24, libadwaita 1.10 and PyGObject, with Python 3.14 or newer.

## Building and running from source

Development happens inside the GNOME 51 SDK, the environment the Flatpak build
uses. Install it once:

```
flatpak install flathub org.gnome.Sdk//51
```

Then, from the checkout:

```
tools/bootstrap   # once: test tools in .venv, and the Meson build in _build
tools/run         # build, install into _install, and start the development build
```

Tests and checks:

```
tools/sdk meson test -C _build
tools/sdk ruff check budha tests
tools/snapshot _build/snapshots   # renders the UI with fake data, for checking by eye
```

## Licence

GPL-3.0-or-later. See [COPYING](COPYING).

Budha's code is written with Claude, Anthropic's AI model; each such commit
carries a `Co-Authored-By: Claude` trailer.

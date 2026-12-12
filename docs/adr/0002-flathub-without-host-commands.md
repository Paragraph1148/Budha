# Ship on Flathub, never running commands outside the sandbox

Budha is meant to be distributed through Flathub, and GNOME Circle requires that. So it never asks for the `org.freedesktop.Flatpak` permission, which is what lets a sandboxed app run commands on the host. Flathub's linter rejects that permission except for Flatpak tools and development apps, so asking for it would put Budha's place on Flathub at risk.

## Consequences

- Budha cannot install Hermes, start a gateway, or run any `hermes` command. All of that is left to the user, and Budha explains how.
- Budha needs only two permissions to reach Hermes: network access (for the loopback WebSocket) and read-only access to the file `~/.hermes/gateway.sock`. A test on 2026-12-12 showed this is enough and keeps Hermes' `.env` and `auth.json` outside the sandbox. Not yet tested: whether a running Budha still reaches a gateway that has been restarted, since a single-file grant may keep pointing at the old socket.
- Until 0.1.0, Budha runs unsandboxed during development. Packaging waits until then.
- The Flatpak manifest and the Flathub submission are written by the maintainer, not an agent, because Flathub bans AI-generated or AI-assisted manifests.

Decided 2026-12-12 by recommendation; the user delegated the grilling answers.

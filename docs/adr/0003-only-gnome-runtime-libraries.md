# Use only libraries the GNOME runtime ships

Budha targets GNOME 51 (Python 3.14, GTK 4.24, libadwaita 1.10) and uses only libraries that come with that runtime: PyGObject, libsoup 3 for the WebSocket, Gio for the Unix socket, libsecret, and the SDK's blueprint-compiler. It has no PyPI dependencies. Every PyPI package becomes a module in the hand-written Flatpak manifest, and every pinned wheel has to be kept up to date. libsoup's WebSocket client supports the subprotocols and the absent `Origin` header that the gateway requires.

## Considered options

- **`websockets`, `httpx` or `aiohttp`:** more familiar APIs, but each one adds vendored modules to the manifest.

## Consequences

- Concurrency uses PyGObject's asyncio integration, wrapped in one small module. Python plans to remove that integration's event-loop policy API in 3.16, and keeping it in one module means it can be replaced in one place.
- Test-only tools such as pytest and ruff are fine, because they never ship.

Decided 2026-12-12 by recommendation; the user delegated the grilling answers.

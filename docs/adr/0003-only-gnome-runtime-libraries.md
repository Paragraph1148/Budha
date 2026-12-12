# Use only libraries the GNOME runtime ships

Budha targets GNOME 51 (Python 3.14, GTK 4.24, libadwaita 1.10) and uses only libraries that come with that runtime: PyGObject, libsoup 3 for the WebSocket, Gio for the Unix socket, libsecret, and the SDK's blueprint-compiler. It has no PyPI dependencies. Every PyPI package becomes a module in the hand-written Flatpak manifest, and every pinned wheel has to be kept up to date. libsoup's WebSocket client supports the subprotocols and the absent `Origin` header that the gateway requires.

## Considered options

- **`websockets`, `httpx` or `aiohttp`:** more familiar APIs, but each one adds vendored modules to the manifest.

## Consequences

- Concurrency uses GLib's own async style (Gio and libsoup `*_async` calls with callbacks and `Gio.Cancellable`), not PyGObject's asyncio integration. That integration is built on `asyncio.AbstractEventLoopPolicy`, which is deprecated from Python 3.14 and slated for removal in 3.16; it already warns on the maintainer's Python 3.15. The research had recommended asyncio; this was changed on 2026-12-12 after that check.
- Test-only tools such as pytest and ruff are fine, because they never ship.

Decided 2026-12-12 by recommendation; the user delegated the grilling answers.

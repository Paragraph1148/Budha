"""Running callbacks on the GLib main context (ADR 0003: callbacks, no asyncio).

The Hermes client takes a scheduler so tests can swap in a manual one.
"""

import threading

from gi.repository import GLib


class GLibScheduler:
    def now(self) -> float:
        return GLib.get_monotonic_time() / 1_000_000

    def call_soon(self, callback, *args):
        return self.call_later(0, callback, *args)

    def call_later(self, seconds: float, callback, *args):
        handle = _Handle()

        def fire():
            handle.source_id = None
            callback(*args)
            return GLib.SOURCE_REMOVE

        handle.source_id = GLib.timeout_add(int(seconds * 1000), fire)
        return handle

    def run_in_thread(self, work, done) -> None:
        """Run `work()` on a worker thread, then `done(result)` on the main context."""

        def worker():
            result = work()

            def deliver():
                done(result)
                return GLib.SOURCE_REMOVE

            GLib.idle_add(deliver)

        threading.Thread(target=worker, daemon=True).start()


class _Handle:
    source_id: int | None = None

    def cancel(self) -> None:
        if self.source_id is not None:
            GLib.source_remove(self.source_id)
            self.source_id = None

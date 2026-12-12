"""Renders Budha's window with FakeHermes to PNG files, for checking the UI by eye.

Run through tools/snapshot, which provides a headless compositor.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gi.repository import Gio, GLib, Gtk  # noqa: E402

import budha  # noqa: E402, F401

Gio.Resource.load(str(ROOT / "_build/budha/ui/budha.gresource"))._register()

from budha.application import Application  # noqa: E402
from budha.hermes.client import Status  # noqa: E402
from tests.ui.fake_hermes import FakeHermes  # noqa: E402

OUT = Path(sys.argv[1])
SCENES = (
    sys.argv[2].split(",")
    if len(sys.argv) > 2
    else [
        "start",
        "conversation",
        "streaming",
        "new-conversation",
        "approval",
        "clarification",
        "reconnecting",
        "activity",
        "about",
        "shortcuts",
        "no-gateway",
        "needs-update",
        "narrow",
    ]
)


def snap(window, name):
    width, height = window.get_width(), window.get_height()
    paintable = Gtk.WidgetPaintable(widget=window)
    snapshot = Gtk.Snapshot()
    paintable.snapshot(snapshot, width, height)
    texture = window.get_renderer().render_texture(snapshot.to_node(), None)
    OUT.mkdir(parents=True, exist_ok=True)
    texture.save_to_png(str(OUT / f"{name}.png"))
    print("saved", OUT / f"{name}.png", flush=True)


def run_scene(scene):
    status = {"no-gateway": Status.NO_GATEWAY, "needs-update": Status.NEEDS_UPDATE}.get(
        scene, Status.CONNECTED
    )
    detail = "Hermes lacks: session-list-cursor-v1" if scene == "needs-update" else None
    # BUDHA_PROFILE=default renders release-style screenshots (no striped header bar).
    release = os.environ.get("BUDHA_PROFILE") == "default"
    app = Application(
        "io.github.Paragraph1148.Budha" if release else "io.github.Paragraph1148.Budha.Devel",
        "0.1.0",
        "default" if release else "development",
        make_hermes=lambda **kw: FakeHermes(status=status, detail=detail, **kw),
    )
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)

    def steps():
        window = app.get_active_window()
        if scene == "narrow":
            window.set_default_size(400, 700)
        yield 600
        if scene in (
            "conversation",
            "narrow",
            "streaming",
            "approval",
            "clarification",
            "reconnecting",
            "activity",
        ):
            window.on_conversation_activated(None, "c1")
            yield 600
        if scene in ("approval", "clarification"):
            from tests.ui import fake_hermes

            window.hermes.hold_turn = True
            window.on_send(None, "Run the tests again")
            yield 500
            if scene == "approval":
                window.hermes.request("c1", fake_hermes.APPROVAL)
            else:
                window.hermes.request("c1", fake_hermes.CLARIFICATION)
            yield 300
        if scene in ("about", "shortcuts"):
            app.activate_action(scene, None)
            yield 700
        if scene == "activity":
            window.activity_split.set_show_sidebar(True)
            window.hermes.hold_turn = True
            window.on_send(None, "Run the tests again")
            yield 500
        if scene == "reconnecting":
            window.show_status(Status.RECONNECTING, None)
            yield 700
        if scene == "streaming":
            window.hermes.hold_turn = True
            window.on_send(None, "Run the tests again")
            yield 500
        if scene == "new-conversation":
            window.new_conversation()
            window.composer.text_view.get_buffer().set_text("Plan a trip to Pune")
            yield 200
            window.composer.on_send()
            yield 800
        snap(window, scene)
        app.quit()

    def activate(_app):
        sequence = steps()

        def next_step():
            try:
                GLib.timeout_add(next(sequence), next_step)
            except StopIteration:
                pass
            return False

        GLib.timeout_add(300, next_step)

    app.connect("activate", activate)
    app.run([])


if __name__ == "__main__":
    for scene in SCENES:
        run_scene(scene)

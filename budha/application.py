from gi.repository import Adw, Gio

from budha.window import Window


class Application(Adw.Application):
    def __init__(self, app_id: str, version: str, profile: str):
        super().__init__(
            application_id=app_id,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
            resource_base_path="/io/github/Paragraph1148/Budha",
        )
        self.version = version
        self.profile = profile

    def do_activate(self):
        window = self.get_active_window() or Window(application=self)
        window.present()

from gi.repository import Adw, Gio

from budha.hermes.client import Hermes
from budha.ui.window import Window


class Application(Adw.Application):
    def __init__(self, app_id: str, version: str, profile: str, make_hermes=Hermes):
        super().__init__(
            application_id=app_id,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
            resource_base_path="/io/github/Paragraph1148/Budha",
        )
        self.version = version
        self.profile = profile
        self._make_hermes = make_hermes
        self.hermes = None
        self._status = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.hermes = self._make_hermes(
            on_status=self._status_changed, on_event=self._event, client_version=self.version
        )
        self.hermes.start()

    def do_activate(self):
        window = self.get_active_window()
        if window is None:
            window = Window(application=self, hermes=self.hermes)
            if self._status is not None:
                window.show_status(*self._status)
        window.present()

    def do_shutdown(self):
        if self.hermes is not None:
            self.hermes.stop()
        Adw.Application.do_shutdown(self)

    def _status_changed(self, status, detail=None):
        self._status = (status, detail)
        for window in self.get_windows():
            window.show_status(status, detail)

    def _event(self, conversation_id, event):
        for window in self.get_windows():
            window.on_event(conversation_id, event)

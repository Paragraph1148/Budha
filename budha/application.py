from gettext import gettext as _

from gi.repository import Adw, Gio, Gtk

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
        self._add_action("about", self._show_about)
        self._add_action("quit", self.quit)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self.set_accels_for_action("window.close", ["<Control>w"])
        self.set_accels_for_action("win.new-conversation", ["<Control>n"])
        self.set_accels_for_action("win.toggle-activity", ["F9"])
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

    def _add_action(self, name, callback):
        action = Gio.SimpleAction(name=name)
        action.connect("activate", lambda *_args: callback())
        self.add_action(action)

    def _show_about(self):
        about = Adw.AboutDialog(
            application_name="Budha",
            application_icon=self.get_application_id(),
            version=self.version,
            developer_name="Paragraph1148",
            license_type=Gtk.License.GPL_3_0,
            website="https://github.com/Paragraph1148/Budha",
            issue_url="https://github.com/Paragraph1148/Budha/issues",
            comments=_("A window onto Hermes Agent, the agent by Nous Research"),
        )
        # Budha's code is written by Claude and that is disclosed (CLAUDE.md).
        about.add_credit_section(_("Code written with"), ["Claude by Anthropic https://claude.ai"])
        about.present(self.get_active_window())

    def _status_changed(self, status, detail=None):
        self._status = (status, detail)
        for window in self.get_windows():
            window.show_status(status, detail)

    def _event(self, conversation_id, event):
        for window in self.get_windows():
            window.on_event(conversation_id, event)

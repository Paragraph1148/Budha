from gi.repository import Adw, Gtk


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/window.ui")
class Window(Adw.ApplicationWindow):
    __gtype_name__ = "BudhaWindow"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # The development build gets the striped header bar, so it is never
        # mistaken for a release build.
        if self.get_application().profile == "development":
            self.add_css_class("devel")

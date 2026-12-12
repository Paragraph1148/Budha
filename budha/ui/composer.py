from gi.repository import Adw, Gdk, GObject, Gtk


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/composer.ui")
class Composer(Adw.Bin):
    """Where the user writes a message. Enter sends, Shift+Enter adds a line, Escape stops."""

    __gtype_name__ = "BudhaComposer"
    __gsignals__ = {
        "send": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        "stop": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    text_view = Gtk.Template.Child()
    button_stack = Gtk.Template.Child()
    send_button = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._running = False
        self.text_view.get_buffer().connect("changed", lambda *_: self._update())
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key_pressed)
        self.text_view.add_controller(keys)

    def set_running(self, running: bool) -> None:
        """While a turn runs, the Send button becomes Stop."""
        self._running = running
        self.button_stack.set_visible_child_name("stop" if running else "send")
        self._update()

    def focus(self) -> None:
        self.text_view.grab_focus()

    @Gtk.Template.Callback()
    def on_send(self, *_args) -> None:
        buffer = self.text_view.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False).strip()
        if not text or self._running:
            return
        buffer.set_text("")
        self.emit("send", text)

    @Gtk.Template.Callback()
    def on_stop(self, *_args) -> None:
        self.emit("stop")

    def _key_pressed(self, _controller, keyval, _keycode, state) -> bool:
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if state & Gdk.ModifierType.SHIFT_MASK:
                return False  # a new line
            self.on_send()
            return True
        if keyval == Gdk.KEY_Escape and self._running:
            self.on_stop()
            return True
        return False

    def _update(self) -> None:
        buffer = self.text_view.get_buffer()
        self.send_button.set_sensitive(buffer.get_char_count() > 0 and not self._running)

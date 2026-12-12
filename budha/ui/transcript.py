from gi.repository import Adw, GLib, Gtk

from budha.ui.turn import TurnWidget


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/transcript.ui")
class Transcript(Adw.Bin):
    """Shows one Conversation and follows its changes."""

    __gtype_name__ = "BudhaTranscript"

    scrolled = Gtk.Template.Child()
    turns = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.conversation = None
        self._widgets = {}
        self._make_turn = TurnWidget

    def set_turn_factory(self, make_turn) -> None:
        """make_turn(turn) builds the widget for a turn (the window passes answer callbacks in)."""
        self._make_turn = make_turn

    def show(self, conversation) -> None:
        if self.conversation is not None:
            self.conversation.disconnect(self._changed)
        self.conversation = conversation
        conversation.connect(self._changed)
        self._rebuild()
        self._scroll_to_end()

    def _rebuild(self) -> None:
        while child := self.turns.get_first_child():
            self.turns.remove(child)
        self._widgets = {}
        for turn in self.conversation.turns:
            self._add(turn)

    def _add(self, turn) -> None:
        widget = self._make_turn(turn)
        self._widgets[id(turn)] = widget
        self.turns.append(widget)

    def _changed(self, change, turn=None) -> None:
        following = self._at_end()
        if change == "turn-added":
            self._add(turn)
        elif change == "turn-changed":
            widget = self._widgets.get(id(turn))
            if widget is not None:
                widget.update()
        elif change == "reset":
            self._rebuild()
        if following or change == "turn-added":
            self._scroll_to_end()

    def _at_end(self) -> bool:
        adjustment = self.scrolled.get_vadjustment()
        return adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 48

    def _scroll_to_end(self) -> None:
        # After layout, so the new height is known.
        def scroll():
            adjustment = self.scrolled.get_vadjustment()
            adjustment.set_value(adjustment.get_upper())
            return GLib.SOURCE_REMOVE

        GLib.idle_add(scroll)

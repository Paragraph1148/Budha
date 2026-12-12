from gi.repository import Adw, Gtk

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
        # Follow new content while the view is at the bottom; stop following
        # once the user scrolls up to read.
        self._following = True
        adjustment = self.scrolled.get_vadjustment()
        adjustment.connect("changed", self._size_changed)
        adjustment.connect("value-changed", self._scrolled)

    def set_turn_factory(self, make_turn) -> None:
        """make_turn(turn) builds the widget for a turn (the window passes answer callbacks in)."""
        self._make_turn = make_turn

    def show(self, conversation) -> None:
        if self.conversation is not None:
            self.conversation.disconnect(self._changed)
        self.conversation = conversation
        conversation.connect(self._changed)
        self._following = True
        self._rebuild()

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
        if change == "turn-added":
            self._following = True  # the user's own message, or a new turn: show it
            self._add(turn)
        elif change == "turn-changed":
            widget = self._widgets.get(id(turn))
            if widget is not None:
                widget.update()
        elif change == "reset":
            self._rebuild()

    def _size_changed(self, adjustment) -> None:
        if self._following:
            adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())

    def _scrolled(self, adjustment) -> None:
        bottom = adjustment.get_upper() - adjustment.get_page_size()
        self._following = adjustment.get_value() >= bottom - 48

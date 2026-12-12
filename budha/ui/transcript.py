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
        # Follow new content while the view is at the bottom; stop following
        # once the user scrolls up to read.
        self._following = True
        self._height = 0.0
        self._scroll_pending = False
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
        self._height = adjustment.get_upper()
        if self._following and not self._scroll_pending:
            # This runs during size allocation, where a new value would not
            # move the content until the next layout; scroll right after it.
            self._scroll_pending = True
            GLib.idle_add(self._scroll_to_end)

    def _scroll_to_end(self) -> bool:
        self._scroll_pending = False
        if self._following:
            adjustment = self.scrolled.get_vadjustment()
            adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
        return GLib.SOURCE_REMOVE

    def _scrolled(self, adjustment) -> None:
        # Layout also moves the value while the content grows; only a move at
        # an unchanged height is the user scrolling.
        if adjustment.get_upper() != self._height:
            return
        bottom = adjustment.get_upper() - adjustment.get_page_size()
        self._following = adjustment.get_value() >= bottom - 48

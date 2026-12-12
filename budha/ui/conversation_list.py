import datetime
from gettext import gettext as _

from gi.repository import Adw, GLib, GObject, Gtk, Pango

from budha.hermes.client import Failure


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/conversation-list.ui")
class ConversationList(Adw.Bin):
    """The sidebar: stored conversations grouped by day, loaded a page at a time."""

    __gtype_name__ = "BudhaConversationList"
    __gsignals__ = {"conversation-activated": (GObject.SignalFlags.RUN_FIRST, None, (str,))}

    stack = Gtk.Template.Child()
    scrolled = Gtk.Template.Child()
    rows = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._load_page = None
        self._next_cursor = None
        self._loading = False
        self._select_when_listed = None
        self._generation = 0  # pages from an earlier load() are dropped
        self._rows: dict[str, _Row] = {}
        self.rows.set_header_func(self._header)

    def load(self, load_page, select: str | None = None) -> None:
        """Start over: `load_page(cursor, done)` fetches one ConversationPage.

        `select` marks that conversation once it is listed.
        """
        self._load_page = load_page
        self._select_when_listed = select
        self._generation += 1
        self._loading = False
        self._next_cursor = None
        self._rows.clear()
        self.rows.remove_all()
        self._fetch(None)

    def __contains__(self, conversation_id: str) -> bool:
        return conversation_id in self._rows

    def select(self, conversation_id: str | None) -> None:
        row = self._rows.get(conversation_id)
        if row is None:
            self.rows.unselect_all()
        else:
            self.rows.select_row(row)

    def retitle(self, conversation_id: str, title: str) -> None:
        row = self._rows.get(conversation_id)
        if row is not None:
            row.set_title(title)

    def _fetch(self, cursor) -> None:
        if self._loading or self._load_page is None:
            return
        self._loading = True
        generation = self._generation
        self._load_page(cursor, lambda page: self._loaded(generation, page))

    def _loaded(self, generation, page) -> None:
        if generation != self._generation:
            return
        self._loading = False
        if isinstance(page, Failure):
            return  # the window shows connection problems
        for summary in page.conversations:
            if summary.conversation_id in self._rows:
                continue  # the store changed between pages; keep the first
            row = _Row(summary)
            self._rows[summary.conversation_id] = row
            self.rows.append(row)
        self._next_cursor = page.next_cursor
        self.stack.set_visible_child_name("list" if self._rows else "empty")
        if self._select_when_listed in self._rows:
            self.select(self._select_when_listed)
            self._select_when_listed = None
        # More pages load when the list is scrolled to its end; a list too
        # short to scroll would never get there, so fill it first.
        if self._next_cursor:
            GLib.idle_add(self._fill)

    def _fill(self) -> bool:
        adjustment = self.scrolled.get_vadjustment()
        if self._next_cursor and adjustment.get_upper() <= adjustment.get_page_size():
            self._fetch(self._next_cursor)
        return GLib.SOURCE_REMOVE

    @Gtk.Template.Callback()
    def on_edge_reached(self, _scrolled, position) -> None:
        if position == Gtk.PositionType.BOTTOM and self._next_cursor:
            self._fetch(self._next_cursor)

    @Gtk.Template.Callback()
    def on_row_activated(self, _list, row) -> None:
        self.emit("conversation-activated", row.conversation_id)

    @staticmethod
    def _header(row, before) -> None:
        group = _day_group(row.last_active)
        if before is not None and _day_group(before.last_active) == group:
            row.set_header(None)
            return
        label = Gtk.Label(label=group, xalign=0, margin_start=12, margin_top=12, margin_bottom=6)
        label.add_css_class("heading")
        label.add_css_class("dim-label")
        row.set_header(label)


class _Row(Gtk.ListBoxRow):
    def __init__(self, summary):
        super().__init__()
        self.conversation_id = summary.conversation_id
        self.last_active = summary.last_active
        self._preview = summary.preview
        self._label = Gtk.Label(
            xalign=0, ellipsize=Pango.EllipsizeMode.END, margin_top=6, margin_bottom=6
        )
        self.set_child(self._label)
        self.set_title(summary.title)

    def set_title(self, title: str) -> None:
        # Hermes titles conversations after a while; until then, show the
        # first line of the first message.
        if not title and self._preview:
            title = self._preview.splitlines()[0]
        self._label.set_label(title or _("Untitled Conversation"))
        self.set_tooltip_text(self._label.get_label())


def _day_group(timestamp: float) -> str:
    day = datetime.date.fromtimestamp(timestamp)
    today = datetime.date.today()
    if day == today:
        return _("Today")
    if day == today - datetime.timedelta(days=1):
        return _("Yesterday")
    return _("Earlier")

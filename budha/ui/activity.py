from gettext import gettext as _

from gi.repository import Adw, Gtk


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/activity.ui")
class Activity(Adw.Bin):
    """The optional side pane: the latest turn's reasoning and tool calls, in order."""

    __gtype_name__ = "BudhaActivity"

    stack = Gtk.Template.Child()
    rows = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.conversation = None

    def show(self, conversation) -> None:
        if self.conversation is not None:
            self.conversation.disconnect(self._changed)
        self.conversation = conversation
        if conversation is not None:
            conversation.connect(self._changed)
        self._refresh()

    def _changed(self, change, turn=None) -> None:
        self._refresh()

    def _refresh(self) -> None:
        self.rows.remove_all()
        turns = self.conversation.turns if self.conversation is not None else []
        turn = turns[-1] if turns else None
        if turn is None or not (turn.reasoning or turn.tool_calls):
            self.stack.set_visible_child_name("empty")
            return
        if turn.reasoning:
            self.rows.append(_row(_("Reasoning"), turn.reasoning, "dialog-information-symbolic"))
        for call in turn.tool_calls:
            if call.failed:
                icon = "dialog-error-symbolic"
            elif call.finished:
                icon = "object-select-symbolic"
            else:
                icon = "content-loading-symbolic"
            detail = call.summary
            if call.result:
                detail = f"{detail}\n{call.result}" if detail else call.result
            self.rows.append(_row(call.name, detail, icon))
        self.stack.set_visible_child_name("activity")


def _row(title, subtitle, icon) -> Adw.ActionRow:
    row = Adw.ActionRow(title=title, use_markup=False, subtitle_lines=6, subtitle_selectable=True)
    row.set_subtitle(subtitle)
    row.add_prefix(Gtk.Image(icon_name=icon))
    return row

from gettext import gettext as _

from gi.repository import Adw, Gtk

from budha.hermes.events import Outcome


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/turn.ui")
class TurnWidget(Gtk.Box):
    """One turn: the message, then reasoning, tool calls and the reply as they arrive."""

    __gtype_name__ = "BudhaTurn"

    message = Gtk.Template.Child()
    automatic_message = Gtk.Template.Child()
    reasoning = Gtk.Template.Child()
    reasoning_text = Gtk.Template.Child()
    tool_calls = Gtk.Template.Child()
    reply = Gtk.Template.Child()
    requests = Gtk.Template.Child()
    spinner = Gtk.Template.Child()
    error = Gtk.Template.Child()
    stopped = Gtk.Template.Child()
    notes = Gtk.Template.Child()

    def __init__(self, turn, **kwargs):
        super().__init__(**kwargs)
        self.turn = turn
        self._tool_rows: dict[str, _ToolCallRow] = {}
        self._notes_shown = 0
        self.update()

    def update(self) -> None:
        turn = self.turn
        _show(self.message, turn.message if not turn.automatic else "")
        _show(self.automatic_message, turn.message if turn.automatic else "")

        self.reasoning.set_visible(bool(turn.reasoning))
        self.reasoning_text.set_label(turn.reasoning)

        for call in turn.tool_calls:
            row = self._tool_rows.get(call.id)
            if row is None:
                row = self._tool_rows[call.id] = _ToolCallRow()
                self.tool_calls.append(row)
            row.update(call)
        self.tool_calls.set_visible(bool(turn.tool_calls))

        _show(self.reply, turn.reply)
        self.spinner.set_visible(
            turn.running and not turn.reply and turn.approval is None and turn.clarification is None
        )
        _show(self.error, turn.error or "")
        self.stopped.set_visible(turn.outcome is Outcome.STOPPED)

        for note in turn.notes[self._notes_shown :]:
            label = Gtk.Label(label=note, xalign=0, wrap=True)
            label.add_css_class("dim-label")
            label.add_css_class("caption")
            self.notes.append(label)
        self._notes_shown = len(turn.notes)


class _ToolCallRow(Adw.ExpanderRow):
    def __init__(self):
        super().__init__(use_markup=False)
        self._status = Gtk.Stack()
        self._status.add_named(Adw.Spinner(), "running")
        self._status.add_named(
            Gtk.Image(icon_name="object-select-symbolic", tooltip_text=_("Finished")), "finished"
        )
        self._status.add_named(
            Gtk.Image(icon_name="dialog-error-symbolic", tooltip_text=_("Failed")), "failed"
        )
        self.add_suffix(self._status)
        self._result = Gtk.Label(
            xalign=0,
            wrap=True,
            wrap_mode=2,
            selectable=True,
            margin_top=8,
            margin_bottom=8,
            margin_start=12,
            margin_end=12,
        )
        self._result.add_css_class("monospace")
        self.add_row(self._result)

    def update(self, call) -> None:
        self.set_title(call.name)
        self.set_subtitle(call.summary)
        self.set_subtitle_lines(2)
        if call.failed:
            self._status.set_visible_child_name("failed")
        elif call.finished:
            self._status.set_visible_child_name("finished")
        else:
            self._status.set_visible_child_name("running")
        self._result.set_label(call.result or "")
        # Calls from history carry no result, so there is nothing to expand.
        # Enabling expansion also expands the row; keep it as the user left it.
        expanded = self.get_expanded()
        self.set_enable_expansion(bool(call.result))
        self.set_expanded(expanded)


def _show(label: Gtk.Label, text: str) -> None:
    label.set_label(text)
    label.set_visible(bool(text))

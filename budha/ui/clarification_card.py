from gettext import gettext as _

from gi.repository import Gtk


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/clarification-card.ui")
class ClarificationCard(Gtk.Box):
    """Shows the agent's questions; Send answers them and Skip cancels."""

    __gtype_name__ = "BudhaClarificationCard"

    questions = Gtk.Template.Child()
    send_button = Gtk.Template.Child()

    def __init__(self, clarification, answer, **kwargs):
        """`answer(clarification, answers)` is called once: a dict by question id, or None."""
        super().__init__(**kwargs)
        self.clarification = clarification
        self._answer = answer
        self._readers = {}
        for question in clarification.questions:
            self.questions.append(self._question(question))

    def _question(self, question) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.append(Gtk.Label(label=question.text, xalign=0, wrap=True))
        if question.choices:
            choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            buttons = []
            group = None
            for text in question.choices:
                button = Gtk.CheckButton(label=text)
                if not question.multiple:
                    # Radio buttons: one answer.
                    if group is None:
                        group = button
                    else:
                        button.set_group(group)
                choices.append(button)
                buttons.append(button)
            box.append(choices)
            if question.multiple:
                self._readers[question.id] = lambda: [
                    b.get_label() for b in buttons if b.get_active()
                ]
            else:
                self._readers[question.id] = lambda: next(
                    (b.get_label() for b in buttons if b.get_active()), None
                )
        else:
            entry = Gtk.Entry(placeholder_text=_("Your answer"))
            entry.update_property([Gtk.AccessibleProperty.LABEL], [question.text])
            entry.connect("activate", lambda *_: self.on_send())
            box.append(entry)
            self._readers[question.id] = lambda: entry.get_text().strip() or None
        return box

    @Gtk.Template.Callback()
    def on_send(self, *_args) -> None:
        # Unanswered questions go as null, which Hermes reads as skipped.
        self._answer(self.clarification, {qid: read() for qid, read in self._readers.items()})

    @Gtk.Template.Callback()
    def on_skip(self, *_args) -> None:
        self._answer(self.clarification, None)

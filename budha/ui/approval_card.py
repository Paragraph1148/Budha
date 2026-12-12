from gettext import gettext as _

from gi.repository import Adw, Gtk

from budha.hermes.events import ApprovalChoice, ApprovalKind

_LABELS = {
    ApprovalChoice.DENY: _("_Deny"),
    ApprovalChoice.ALLOW_ONCE: _("Allow _Once"),
    ApprovalChoice.ALLOW_FOR_CONVERSATION: _("Allow for This _Conversation"),
    ApprovalChoice.ALWAYS_ALLOW: _("_Always Allow"),
}


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/approval-card.ui")
class ApprovalCard(Gtk.Box):
    """Asks the user whether the agent may run a command or use a folder or the network."""

    __gtype_name__ = "BudhaApprovalCard"

    heading = Gtk.Template.Child()
    subject = Gtk.Template.Child()
    description = Gtk.Template.Child()
    buttons = Gtk.Template.Child()

    def __init__(self, approval, answer, **kwargs):
        """`answer(approval, choice)` is called once, with the user's ApprovalChoice."""
        super().__init__(**kwargs)
        self.approval = approval
        self._answer = answer

        if approval.kind is ApprovalKind.FOLDER:
            self.heading.set_label(_("Allow Folder Access?"))
            access = _("read and write") if approval.read_write else _("read only")
            self.subject.set_label(f"{approval.folder or ''}\n({access})")
        elif approval.kind is ApprovalKind.NETWORK:
            self.heading.set_label(_("Allow Network Access?"))
            self.subject.set_label(approval.host or "")
        else:
            self.heading.set_label(_("Run This Command?"))
            self.subject.set_label(approval.command or "")
        self.description.set_label(approval.description)
        self.description.set_visible(bool(approval.description))

        # Least to most permissive, with the safe choice first.
        for choice in ApprovalChoice:
            if choice in approval.choices:
                button = Gtk.Button(label=_LABELS[choice], use_underline=True)
                if choice is ApprovalChoice.ALLOW_ONCE:
                    button.add_css_class("suggested-action")
                button.connect("clicked", self._clicked, choice)
                self.buttons.append(button)

    def _clicked(self, _button, choice) -> None:
        if choice is ApprovalChoice.ALWAYS_ALLOW:
            self._confirm_always()
        else:
            self._answer(self.approval, choice)

    def _confirm_always(self) -> None:
        dialog = Adw.AlertDialog(
            heading=_("Always Allow This?"),
            body=_("Hermes will not ask again before doing this, in any conversation."),
        )
        dialog.add_response("cancel", _("_Cancel"))
        dialog.add_response("always", _("_Always Allow"))
        dialog.set_response_appearance("always", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def responded(_dialog, response):
            if response == "always":
                self._answer(self.approval, ApprovalChoice.ALWAYS_ALLOW)

        dialog.connect("response", responded)
        dialog.present(self)

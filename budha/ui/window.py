from gettext import gettext as _

from gi.repository import Adw, Gio, Gtk

from budha.conversation import Conversation
from budha.hermes.client import Status
from budha.hermes.events import Outcome, TurnFinished

# Imported for their side effect: registering the template types window.ui uses.
from budha.ui.composer import Composer  # noqa: F401
from budha.ui.conversation_list import ConversationList  # noqa: F401
from budha.ui.transcript import Transcript  # noqa: F401
from budha.ui.turn import TurnWidget


@Gtk.Template(resource_path="/io/github/Paragraph1148/Budha/window.ui")
class Window(Adw.ApplicationWindow):
    __gtype_name__ = "BudhaWindow"

    toasts = Gtk.Template.Child()
    stack = Gtk.Template.Child()
    status_page = Gtk.Template.Child()
    status_detail = Gtk.Template.Child()
    install_link = Gtk.Template.Child()
    split_view = Gtk.Template.Child()
    conversation_list = Gtk.Template.Child()
    content_page = Gtk.Template.Child()
    window_title = Gtk.Template.Child()
    reconnecting_banner = Gtk.Template.Child()
    content_stack = Gtk.Template.Child()
    composer = Gtk.Template.Child()
    transcript = Gtk.Template.Child()

    def __init__(self, hermes, **kwargs):
        super().__init__(**kwargs)
        self.hermes = hermes
        self.conversation: Conversation | None = None
        self._listed = False
        self._opening = None  # the conversation id being opened, to drop stale replies

        # The development build gets the striped header bar, so it is never
        # mistaken for a release build.
        if self.get_application().profile == "development":
            self.add_css_class("devel")

        self.transcript.set_turn_factory(
            lambda turn: TurnWidget(
                turn,
                answer_approval=self._answer_approval,
                answer_clarification=self._answer_clarification,
            )
        )
        self._add_action("new-conversation", self.new_conversation)
        self._add_action("retry", lambda: self.hermes.retry())

    def _add_action(self, name, callback) -> None:
        action = Gio.SimpleAction(name=name)
        action.connect("activate", lambda *_: callback())
        self.add_action(action)

    # Connection status

    def show_status(self, status: Status, detail: str | None) -> None:
        self.reconnecting_banner.set_revealed(status is Status.RECONNECTING)
        if status is Status.CONNECTING:
            if self.stack.get_visible_child_name() != "main":
                self.stack.set_visible_child_name("connecting")
        elif status is Status.CONNECTED:
            self.stack.set_visible_child_name("main")
            if not self._listed:
                self._listed = True
                self.conversation_list.load(self.hermes.list_conversations)
        elif status is Status.NO_GATEWAY:
            self._show_problem(
                _("Hermes Isn’t Running"),
                _(
                    "Start it with <tt>hermes gateway start</tt> in a terminal. "
                    "Budha connects as soon as it is running."
                ),
                detail,
                show_install=True,
            )
        elif status is Status.NEEDS_UPDATE:
            self._show_problem(
                _("Hermes Needs Updating"),
                _("Budha needs Hermes 1.0 or newer. Update it with <tt>hermes update</tt>."),
                detail,
                show_install=False,
            )

    def _show_problem(self, title, description, detail, show_install) -> None:
        self.status_page.set_title(title)
        self.status_page.set_description(description)
        self.status_detail.set_label(detail or "")
        self.status_detail.set_visible(bool(detail))
        self.install_link.set_visible(show_install)
        self.stack.set_visible_child_name("status")

    # Conversations

    def new_conversation(self) -> None:
        self._opening = None
        self._show_conversation(None)
        self.conversation_list.select(None)
        self.content_stack.set_visible_child_name("start")
        self.split_view.set_show_content(True)
        self.composer.focus()

    @Gtk.Template.Callback()
    def on_send(self, _composer, text: str) -> None:
        if self.conversation is None:
            self._start_conversation(text)
        else:
            self._send(self.conversation, text)

    @Gtk.Template.Callback()
    def on_stop(self, _composer) -> None:
        if self.conversation is not None:
            self.hermes.stop_turn(self.conversation.conversation_id)

    def _start_conversation(self, text: str) -> None:
        self.composer.set_running(True)

        def created(result):
            if isinstance(result, str):
                conversation = Conversation(conversation_id=result)
                self._opening = result
                self._show_conversation(conversation)
                self.content_stack.set_visible_child_name("conversation")
                self._send(conversation, text)
                # The new conversation goes to the top of the sidebar.
                self.conversation_list.load(self.hermes.list_conversations, select=result)
            else:
                self.composer.set_running(False)
                self._toast(_("Could not start a conversation: {}").format(result.message))

        self.hermes.create_conversation(None, created)

    def _send(self, conversation: Conversation, text: str) -> None:
        conversation.add_message(text)

        def sent(failure):
            if failure is not None and conversation.running:
                conversation.apply(TurnFinished(Outcome.FAILED, error=failure.message))

        self.hermes.send_message(conversation.conversation_id, text, sent)

    @Gtk.Template.Callback()
    def on_conversation_activated(self, _list, conversation_id: str) -> None:
        self._opening = conversation_id
        self.content_stack.set_visible_child_name("loading")
        self.split_view.set_show_content(True)

        def opened(result):
            if self._opening != conversation_id:
                return  # the user moved on
            if not hasattr(result, "turns"):
                self.content_stack.set_visible_child_name("start")
                self._toast(_("Could not open the conversation: {}").format(result.message))
                return
            self._show_conversation(Conversation.from_opened(result))
            self.content_stack.set_visible_child_name("conversation")

        self.hermes.open_conversation(conversation_id, opened)

    def _show_conversation(self, conversation: Conversation | None) -> None:
        if self.conversation is not None:
            self.conversation.disconnect(self._conversation_changed)
        self.conversation = conversation
        if conversation is not None:
            conversation.connect(self._conversation_changed)
            self.transcript.show(conversation)
        self.composer.set_running(conversation is not None and conversation.running)
        self._update_title()

    def _conversation_changed(self, change, turn=None) -> None:
        conversation = self.conversation
        self.composer.set_running(conversation.running)
        # A new conversation is only listed once Hermes has stored it, which
        # can be after the sidebar reloaded for it; look again when it settles.
        settled = change == "retitled" or (change == "turn-changed" and not conversation.running)
        if settled and conversation.conversation_id not in self.conversation_list:
            self.conversation_list.load(
                self.hermes.list_conversations, select=conversation.conversation_id
            )
        if change in ("retitled", "reset", "turn-added"):
            self._update_title()
            self.conversation_list.retitle(
                self.conversation.conversation_id, self.conversation.title
            )

    def _update_title(self) -> None:
        conversation = self.conversation
        if conversation is None:
            self.window_title.set_title(_("New Conversation") if self._opening is None else "Budha")
            self.window_title.set_subtitle("")
            return
        # Until Hermes titles it, a conversation goes by its first message.
        first = next((t.message for t in conversation.turns if t.message and not t.automatic), "")
        title = conversation.title or first.split("\n")[0] or _("New Conversation")
        self.window_title.set_title(title)
        self.window_title.set_subtitle(conversation.model)
        self.content_page.set_title(title)

    def _answer_approval(self, approval, choice) -> None:
        self.hermes.answer_approval(approval, choice)
        if self.conversation is not None:
            self.conversation.answered(approval.request_id)

    def _answer_clarification(self, clarification, answers) -> None:
        self.hermes.answer_clarification(clarification, answers)
        if self.conversation is not None:
            self.conversation.answered(clarification.request_id)

    def on_event(self, conversation_id: str, event) -> None:
        if self.conversation is not None and self.conversation.conversation_id == conversation_id:
            self.conversation.apply(event)

    def _toast(self, message: str) -> None:
        self.toasts.add_toast(Adw.Toast(title=message, use_markup=False))

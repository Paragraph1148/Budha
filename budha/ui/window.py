from gettext import gettext as _

from gi.repository import Adw, Gio, GLib, Gtk

from budha.conversation import Conversation
from budha.hermes.client import Failure, Status
from budha.hermes.events import ModelChoice, Outcome, TurnFinished

# Imported for their side effect: registering the template types window.ui uses.
from budha.ui.activity import Activity  # noqa: F401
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
    model_button = Gtk.Template.Child()
    activity_split = Gtk.Template.Child()
    activity = Gtk.Template.Child()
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

        self.settings = Gio.Settings(schema_id=self.get_application().get_application_id())
        self.settings.bind(
            "show-activity", self.activity_split, "show-sidebar", Gio.SettingsBindFlags.DEFAULT
        )
        self.settings.bind("window-width", self, "default-width", Gio.SettingsBindFlags.DEFAULT)
        self.settings.bind("window-height", self, "default-height", Gio.SettingsBindFlags.DEFAULT)
        self.settings.bind("window-maximized", self, "maximized", Gio.SettingsBindFlags.DEFAULT)

        self.transcript.set_turn_factory(
            lambda turn: TurnWidget(
                turn,
                answer_approval=self._answer_approval,
                answer_clarification=self._answer_clarification,
            )
        )
        self._add_action("new-conversation", self.new_conversation)
        self._add_action("retry", lambda: self.hermes.retry())
        self._add_action(
            "toggle-activity",
            lambda: self.activity_split.set_show_sidebar(
                not self.activity_split.get_show_sidebar()
            ),
        )

        # The model menu: a radio action whose state is a key into _models.
        self._models = {}  # key -> ModelChoice
        self._default_model = None  # Hermes' current model, for new conversations
        self._new_model = None  # the user's pick for a conversation not created yet
        self._model_action = Gio.SimpleAction.new_stateful(
            "model", GLib.VariantType.new("s"), GLib.Variant("s", "")
        )
        self._model_action.connect("activate", self._model_chosen)
        self.add_action(self._model_action)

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
                self.hermes.list_models(self._models_listed)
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
        self.composer.set_sensitive(True)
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
        # Show the message at once; the conversation exists in Hermes a moment later.
        model = self._new_model or self._default_model
        self._new_model = None  # a pick applies to one new conversation
        conversation = Conversation(
            model=model.model if model else "", provider=model.provider if model else ""
        )
        self._opening = None
        self._show_conversation(conversation)
        self.content_stack.set_visible_child_name("conversation")
        conversation.add_message(text)

        def created(result):
            if isinstance(result, Failure):
                conversation.apply(TurnFinished(Outcome.FAILED, error=result.message))
                return
            conversation.conversation_id = result
            self._submit(conversation, text)
            # The new conversation goes to the top of the sidebar.
            self.conversation_list.load(self.hermes.list_conversations, select=result)

        self.hermes.create_conversation(model, created)

    def _send(self, conversation: Conversation, text: str) -> None:
        conversation.add_message(text)
        self._submit(conversation, text)

    def _submit(self, conversation: Conversation, text: str) -> None:
        def sent(failure):
            if failure is not None and conversation.running:
                conversation.apply(TurnFinished(Outcome.FAILED, error=failure.message))

        self.hermes.send_message(conversation.conversation_id, text, sent)

    @Gtk.Template.Callback()
    def on_conversation_activated(self, _list, conversation_id: str) -> None:
        self._opening = conversation_id
        # Nothing is open while loading, so a message typed meanwhile cannot
        # go to the conversation that was shown before.
        self._show_conversation(None)
        self.composer.set_sensitive(False)
        self.content_stack.set_visible_child_name("loading")
        self.split_view.set_show_content(True)

        def opened(result):
            if self._opening != conversation_id:
                return  # the user moved on
            self.composer.set_sensitive(True)
            if isinstance(result, Failure):
                self.content_stack.set_visible_child_name("start")
                self._toast(_("Could not open the conversation: {}").format(result.message))
                return
            self._show_conversation(Conversation.from_opened(result))
            self.content_stack.set_visible_child_name("conversation")

        self.hermes.open_conversation(conversation_id, opened)

    def _show_conversation(self, conversation: Conversation | None) -> None:
        if self.conversation is not None:
            self.conversation.disconnect(self._conversation_changed)
            leaving = self.conversation.conversation_id
            if leaving is not None and (
                conversation is None or conversation.conversation_id != leaving
            ):
                self.hermes.close_conversation(leaving)
        self.conversation = conversation
        if conversation is not None:
            conversation.connect(self._conversation_changed)
            self.transcript.show(conversation)
        self.activity.show(conversation)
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

    # Models

    def _models_listed(self, choices) -> None:
        if isinstance(choices, Failure):
            return  # the menu stays hidden
        self._default_model = choices.current
        menu = Gio.Menu()
        self._models = {}
        for p, provider in enumerate(choices.providers):
            section = Gio.Menu()
            # Long catalogues (OpenRouter lists hundreds) are cut to their head.
            models = list(provider.models[:25])
            if choices.current in provider.models and choices.current not in models:
                models.append(choices.current)  # the current model is always offered
            for m, model in enumerate(models):
                key = f"{p}:{m}"
                self._models[key] = model
                section.append(model.model, f"win.model::{key}")
            menu.append_section(provider.name, section)
        self.model_button.set_menu_model(menu)
        self.model_button.set_visible(bool(self._models))
        self._update_model_button()

    def _model_chosen(self, action, target) -> None:
        model = self._models.get(target.get_string())
        if model is None:
            return
        conversation = self.conversation
        if conversation is None:
            self._new_model = model
            self._update_model_button()
            return

        def switched(failure):
            if failure is not None:
                self._toast(_("Could not switch the model: {}").format(failure.message))
                return
            conversation.model, conversation.provider = model.model, model.provider
            self._update_model_button()

        self.hermes.choose_model(conversation.conversation_id, model, switched)

    def _current_model(self):
        if self.conversation is not None:
            if not self.conversation.model:
                return None
            return ModelChoice(self.conversation.provider, self.conversation.model)
        return self._new_model or self._default_model

    def _update_model_button(self) -> None:
        current = self._current_model()
        self.model_button.set_label(current.model if current else _("Model"))
        key = next((k for k, m in self._models.items() if m == current), "")
        self._model_action.set_state(GLib.Variant("s", key))

    def _update_title(self) -> None:
        self._update_model_button()
        conversation = self.conversation
        if conversation is None:
            self.window_title.set_title(_("New Conversation") if self._opening is None else "Budha")
            self.window_title.set_subtitle("")
            return
        # Until Hermes titles it, a conversation goes by its first message.
        first = next((t.message for t in conversation.turns if t.message and not t.automatic), "")
        title = conversation.title or first.split("\n")[0] or _("New Conversation")
        self.window_title.set_title(title)
        self.window_title.set_subtitle("")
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

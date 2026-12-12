#!/usr/bin/env python3
# PROTOTYPE: throwaway, lives only on the prototype/ui-variants branch.
#
# Question: what should Budha v0.1 (a chat client for Hermes Agent) look like?
# Plan: three structurally different layouts in one GTK4/libadwaita window,
# switched with the floating pill at the bottom (or Alt+Left / Alt+Right).
# Hermes is faked: replies, reasoning, tool calls and approvals are scripted.
#
# Run:  python3 prototype/budha_prototype.py [--variant A|B|C]
# Screenshots:  python3 prototype/budha_prototype.py --screenshot OUT_DIR

import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gdk, Gtk  # noqa: E402

MODELS = ["Hermes 4 405B", "Hermes 4 70B", "Claude Opus 5.5 (OpenRouter)", "Local: llama.cpp"]

# Each turn: user text, reasoning, tool calls, reply. Tool status is ok/denied.
CONVERSATIONS = [
    {
        "title": "Tidy the Budha repo",
        "when": "Today",
        "turns": [
            {
                "user": "What's in my Budha project folder?",
                "reasoning": "The user wants a listing. Reading the folder is safe, so no approval needed.",
                "tools": [{"name": "read_folder", "args": "~/Personal-projects/Budha",
                           "output": "CHANGELOG.md  CLAUDE.md  COPYING  README.md  docs/", "status": "ok"}],
                "reply": "It has the licence, a README, a changelog, the agent instructions and a docs/ folder with three research notes. No code yet.",
            }
        ],
    },
    {"title": "Plan a trip to Pune", "when": "Today", "turns": [
        {"user": "Find trains from Mumbai to Pune on Saturday morning.", "reasoning": "", "tools": [
            {"name": "web_search", "args": "Mumbai Pune trains Saturday", "output": "12 results", "status": "ok"}],
         "reply": "The Deccan Queen leaves CSMT at 17:10, but for the morning the Intercity at 06:40 and the Pragati at 07:50 are the best fits."}]},
    {"title": "Why is pytest flaky?", "when": "Earlier", "turns": [
        {"user": "My tests fail one run in five.", "reasoning": "", "tools": [],
         "reply": "Usually that means shared state or timing. Share the failing test and I'll look."}]},
    {"title": "Summarise the GNOME HIG", "when": "Earlier", "turns": [
        {"user": "Give me the HIG rules for header bars.", "reasoning": "", "tools": [],
         "reply": "Keep the title centred, primary actions on the start, the main menu on the end, and at most a few buttons."}]},
]

# What Hermes "does" when you send any new message.
SCRIPT = {
    "reasoning": "The user wants me to act on the project. I'll look at the files first, then run the tests. Running a command needs approval.",
    "tools": [
        {"name": "read_file", "args": "README.md", "output": "# Budha\nA GNOME app for Hermes Agent.", "approval": False},
        {"name": "terminal", "args": "cd ~/Personal-projects/Budha && pytest -q", "output": "no tests ran in 0.01s", "approval": True},
    ],
    "reply_ok": "I read the README and ran the test suite. There are no tests yet, which matches the project being in the design phase. Want me to set up pytest with a first smoke test?",
    "reply_denied": "Understood, I didn't run the command. From the README alone: this is a GNOME app for Hermes Agent and there's no code yet.",
}


class FakeHermes:
    """Plays SCRIPT into a view, a few characters at a time, like a stream."""

    def __init__(self, on_state):
        self.on_state = on_state
        self.source = None
        self.streaming = False
        self.pending = None
        self.fast = False

    def cancel(self):
        if self.source:
            GLib.source_remove(self.source)
        self.source = None
        self.streaming = False
        self.pending = None

    def run(self, view, text):
        self.cancel()
        self.view = view
        self.streaming = True
        view.begin_turn(text)
        steps = [("reasoning", SCRIPT["reasoning"])]
        for tool in SCRIPT["tools"]:
            steps.append(("tool", tool))
        self.steps = steps
        self.denied = False
        self.on_state()
        self._next()

    def _later(self, ms, fn):
        self.source = GLib.timeout_add(1 if self.fast else ms, fn)

    def _next(self):
        if not self.steps:
            reply = SCRIPT["reply_denied"] if self.denied else SCRIPT["reply_ok"]
            return self._stream(reply, self.view.text, self._finish)
        kind, payload = self.steps.pop(0)
        if kind == "reasoning":
            self._stream(payload, self.view.reasoning, self._next)
        else:
            self.view.tool_start(payload)
            if payload["approval"]:
                self.pending = payload
                self.on_state()
                self.view.ask_approval(payload, self._answer)
            else:
                self._later(600, lambda: self._tool_done(payload, "ok"))

    def _answer(self, allowed):
        if self.pending is None:  # the stream was cancelled, e.g. by a variant switch
            return
        tool, self.pending = self.pending, None
        self.on_state()
        if allowed:
            self._later(700, lambda: self._tool_done(tool, "ok"))
        else:
            self.denied = True
            self._tool_done(tool, "denied")

    def _tool_done(self, tool, status):
        self.source = None
        self.view.tool_end(tool, status, tool["output"] if status == "ok" else "")
        self._next()
        return False

    def _stream(self, text, sink, then):
        pos = 0

        def tick():
            nonlocal pos
            sink(text[pos:pos + 4])
            pos += 4
            if pos >= len(text):
                self.source = None
                then()
                return False
            return True

        self.source = GLib.timeout_add(1 if self.fast else 25, tick)

    def _finish(self):
        self.streaming = False
        self.view.end_turn()
        self.on_state()


def replay(view, turn):
    """Renders a stored turn instantly through the same hooks as the stream."""
    view.begin_turn(turn["user"])
    if turn["reasoning"]:
        view.reasoning(turn["reasoning"])
    for tool in turn["tools"]:
        view.tool_start(tool)
        view.tool_end(tool, tool["status"], tool["output"])
    view.text(turn["reply"])
    view.end_turn()


def label(text, *classes, wrap=True, xalign=0.0, selectable=False):
    lbl = Gtk.Label(label=text, wrap=wrap, xalign=xalign, selectable=selectable)
    lbl.set_wrap_mode(2)  # Pango.WrapMode.WORD_CHAR
    for c in classes:
        lbl.add_css_class(c)
    return lbl


def scrolled(child):
    sw = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
    sw.set_child(child)
    return sw


def scroll_to_end(sw):
    def go():
        adj = sw.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False
    GLib.idle_add(go)


def model_menu_button(app):
    """Header-bar model picker shared by variants A and B."""
    dd = Gtk.DropDown.new_from_strings(MODELS)
    dd.set_selected(MODELS.index(app.model))
    dd.set_tooltip_text("Model")
    dd.connect("notify::selected", lambda d, _p: app.set_model(MODELS[d.get_selected()]))
    return dd


# ---------------------------------------------------------------- Variant A
class VariantA:
    """Classic split view: sidebar of conversations, chat bubbles, inline approvals."""

    name = "Sidebar + chat bubbles"

    def __init__(self, app):
        self.app = app
        self.sidebar = Adw.Sidebar()
        sections = {}
        self.index = []
        for conv in CONVERSATIONS:
            if conv["when"] not in sections:
                sections[conv["when"]] = Adw.SidebarSection(title=conv["when"])
                self.sidebar.append(sections[conv["when"]])
            item = Adw.SidebarItem(title=conv["title"], icon_name="user-available-symbolic")
            sections[conv["when"]].append(item)
            self.index.append(conv)
        self.sidebar.connect("activated", lambda _s, i: self.open(self.index[i]))

        side_tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        new = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="New Conversation")
        new.connect("clicked", lambda _b: self.open(None))
        hb.pack_start(new)
        menu = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main Menu")
        hb.pack_end(menu)
        side_tv.add_top_bar(hb)
        side_tv.set_content(self.sidebar)

        self.content_tv = Adw.ToolbarView()
        chb = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title="Budha")
        chb.set_title_widget(self.title)
        chb.pack_end(model_menu_button(app))
        self.content_tv.add_top_bar(chb)

        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                           margin_top=18, margin_bottom=18, margin_start=12, margin_end=12)
        clamp = Adw.Clamp(maximum_size=760, child=self.box)
        self.sw = scrolled(clamp)
        self.content_tv.set_content(self.sw)

        composer = Gtk.Box(spacing=6, margin_top=6, margin_bottom=6, margin_start=12, margin_end=12)
        self.entry = Gtk.Entry(hexpand=True, placeholder_text="Message Hermes")
        self.entry.connect("activate", self.send)
        send = Gtk.Button(icon_name="go-up-symbolic", tooltip_text="Send")
        send.add_css_class("circular")
        send.add_css_class("suggested-action")
        send.connect("clicked", self.send)
        composer.append(self.entry)
        composer.append(send)
        self.content_tv.add_bottom_bar(Adw.Clamp(maximum_size=760, child=composer))

        self.widget = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage(child=side_tv, title="Conversations"),
            content=Adw.NavigationPage(child=self.content_tv, title="Chat"),
        )
        self.widget.set_min_sidebar_width(240)
        self.open(CONVERSATIONS[0])

    def open(self, conv):
        self.app.hermes.cancel()
        self.app.conversation = conv["title"] if conv else "New Conversation"
        self.title.set_title(self.app.conversation)
        self.title.set_subtitle(self.app.model)
        while child := self.box.get_first_child():
            self.box.remove(child)
        if conv is None:
            self.box.append(Adw.StatusPage(icon_name="user-available-symbolic",
                                           title="New Conversation",
                                           description="Ask Hermes anything"))
        else:
            for turn in conv["turns"]:
                replay(self, turn)
        self.app.refresh_state()

    def send(self, *_):
        text = self.entry.get_text().strip() or "Run the tests in Budha"
        self.entry.set_text("")
        if isinstance(self.box.get_first_child(), Adw.StatusPage):
            self.box.remove(self.box.get_first_child())
        self.app.hermes.run(self, text)

    # stream hooks
    def begin_turn(self, text):
        frame = Gtk.Box(halign=Gtk.Align.END)
        frame.add_css_class("card")
        inner = label(text, selectable=True)
        inner.set_margin_top(10); inner.set_margin_bottom(10)
        inner.set_margin_start(14); inner.set_margin_end(14)
        frame.append(inner)
        frame.set_margin_start(80)
        self.box.append(frame)
        self.turn = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.box.append(self.turn)
        self.reason_lbl = None
        self.reply_lbl = None
        self.tools = {}
        scroll_to_end(self.sw)

    def reasoning(self, chunk):
        if not self.reason_lbl:
            exp = Gtk.Expander(label="Thinking…")
            exp.add_css_class("dim-label")
            self.reason_lbl = label("", "dim-label")
            exp.set_child(self.reason_lbl)
            self.turn.append(exp)
            self.reason_exp = exp
        self.reason_lbl.set_label(self.reason_lbl.get_label() + chunk)

    def tool_start(self, tool):
        if self.reason_lbl:
            self.reason_exp.set_label("Thought for a few seconds")
        row = Adw.ExpanderRow(use_markup=False)
        row.set_title(tool["name"])
        row.set_subtitle(tool["args"])
        spin = Adw.Spinner()
        row.add_suffix(spin)
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        lb.append(row)
        self.turn.append(lb)
        self.tools[tool["name"]] = (row, spin, lb)
        scroll_to_end(self.sw)

    def ask_approval(self, tool, answer):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                        margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        inner.append(label("Run this command?", "heading"))
        inner.append(label(tool["args"], "monospace"))
        buttons = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        deny = Gtk.Button(label="_Deny", use_underline=True)
        allow = Gtk.Button(label="_Run", use_underline=True)
        allow.add_css_class("suggested-action")
        buttons.append(deny)
        buttons.append(allow)
        inner.append(buttons)
        card.append(inner)
        self.turn.append(card)

        def pick(ok):
            self.turn.remove(card)
            answer(ok)
        self.pick = pick
        deny.connect("clicked", lambda _b: pick(False))
        allow.connect("clicked", lambda _b: pick(True))
        scroll_to_end(self.sw)

    def tool_end(self, tool, status, output):
        row, spin, _lb = self.tools[tool["name"]]
        row.remove(spin)
        icon = "object-select-symbolic" if status == "ok" else "action-unavailable-symbolic"
        row.add_suffix(Gtk.Image(icon_name=icon))
        if status == "denied":
            row.set_subtitle(tool["args"] + " — denied")
        else:
            row.add_row(Adw.ActionRow(title=output, title_selectable=True, use_markup=False, css_classes=["monospace"]))

    def text(self, chunk):
        if self.reason_lbl:
            self.reason_exp.set_label("Thought for a few seconds")
        if not self.reply_lbl:
            self.reply_lbl = label("", selectable=True)
            self.turn.append(self.reply_lbl)
        self.reply_lbl.set_label(self.reply_lbl.get_label() + chunk)
        scroll_to_end(self.sw)

    def end_turn(self):
        pass


# ---------------------------------------------------------------- Variant B
class VariantB:
    """Start page + focused chat: plain text transcript, Activity pane on the right, approvals as dialogs."""

    name = "Start page + activity pane"

    def __init__(self, app):
        self.app = app
        self.nav = Adw.NavigationView()
        self.nav.add(self._home())
        self.widget = self.nav

    def _home(self):
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main Menu"))
        tv.add_top_bar(hb)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                      margin_top=48, margin_bottom=24, margin_start=12, margin_end=12)
        box.append(label("What should Hermes do?", "title-1", xalign=0.5))
        entry_row = Gtk.Box(spacing=6)
        self.home_entry = Gtk.Entry(hexpand=True, placeholder_text="Describe a task")
        self.home_entry.add_css_class("card")
        go = Gtk.Button(icon_name="go-next-symbolic", tooltip_text="Start")
        go.add_css_class("suggested-action")
        go.add_css_class("circular")
        start = lambda *_: self.start(self.home_entry.get_text().strip() or "Run the tests in Budha")
        self.home_entry.connect("activate", start)
        go.connect("clicked", start)
        entry_row.append(self.home_entry)
        entry_row.append(go)
        box.append(entry_row)

        tg = Adw.ToggleGroup(halign=Gtk.Align.CENTER)
        for m in MODELS[:3]:
            tg.add(Adw.Toggle(label=m.split(" (")[0], name=m))
        tg.set_active_name(self.app.model if self.app.model in MODELS[:3] else MODELS[0])
        tg.connect("notify::active-name", lambda g, _p: self.app.set_model(g.get_active_name()))
        box.append(tg)

        box.append(label("Recent", "heading"))
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        for conv in CONVERSATIONS:
            row = Adw.ActionRow(title=conv["title"], subtitle=conv["turns"][-1]["reply"][:70] + "…",
                                activatable=True, use_markup=False)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, c=conv: self.open(c))
            lb.append(row)
        box.append(lb)
        tv.set_content(scrolled(Adw.Clamp(maximum_size=640, child=box)))
        self.app.conversation = "(start page)"
        return Adw.NavigationPage(child=tv, title="Budha", tag="home")

    def _chat_page(self, title):
        self.transcript = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                                  margin_top=24, margin_bottom=24, margin_start=18, margin_end=18)
        self.sw = scrolled(Adw.Clamp(maximum_size=700, child=self.transcript))

        self.activity = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.activity.add_css_class("navigation-sidebar")
        act_tv = Adw.ToolbarView()
        ahb = Adw.HeaderBar(show_title=False)
        ahb.pack_start(label("Activity", "heading"))
        act_tv.add_top_bar(ahb)
        act_tv.set_content(scrolled(self.activity))

        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        self.wt = Adw.WindowTitle(title=title, subtitle=self.app.model)
        hb.set_title_widget(self.wt)
        toggle = Gtk.ToggleButton(icon_name="view-dual-symbolic", tooltip_text="Show Activity", active=True)
        hb.pack_end(toggle)
        tv.add_top_bar(hb)
        tv.set_content(self.sw)
        composer = Gtk.Box(spacing=6, margin_top=6, margin_bottom=6, margin_start=12, margin_end=12)
        self.entry = Gtk.Entry(hexpand=True, placeholder_text="Reply to Hermes")
        self.entry.connect("activate", lambda *_: self.app.hermes.run(self, self.entry.get_text().strip() or "Run the tests in Budha") or self.entry.set_text(""))
        composer.append(self.entry)
        tv.add_bottom_bar(Adw.Clamp(maximum_size=700, child=composer))

        split = Adw.OverlaySplitView(sidebar=act_tv, content=tv,
                                     sidebar_position=Gtk.PackType.END, show_sidebar=True)
        toggle.bind_property("active", split, "show-sidebar", 1 | 2)  # SYNC_CREATE | BIDIRECTIONAL
        return Adw.NavigationPage(child=split, title=title)

    def open(self, conv):
        self.app.hermes.cancel()
        self.app.conversation = conv["title"]
        self.nav.push(self._chat_page(conv["title"]))
        for turn in conv["turns"]:
            replay(self, turn)
        self.app.refresh_state()

    def start(self, text):
        self.app.conversation = text[:40]
        self.nav.push(self._chat_page(text[:40]))
        self.app.hermes.run(self, text)

    def _activity(self, icon, title, subtitle=""):
        row = Adw.ActionRow(use_markup=False, subtitle_lines=3)
        row.set_title(title)
        row.set_subtitle(subtitle)
        img = Gtk.Image(icon_name=icon)
        row.add_prefix(img)
        self.activity.append(row)
        return row, img

    def begin_turn(self, text):
        self.transcript.append(label("You", "caption-heading", "dim-label"))
        self.transcript.append(label(text, selectable=True))
        self.transcript.append(label("Hermes", "caption-heading", "accent"))
        self.reply = label("", selectable=True)
        self.transcript.append(self.reply)
        self.reason_row = None
        self.rows = {}
        scroll_to_end(self.sw)

    def reasoning(self, chunk):
        if not self.reason_row:
            self.reason_row, _ = self._activity("dialog-information-symbolic", "Thinking")
        self.reason_row.set_subtitle(self.reason_row.get_subtitle() + chunk)

    def tool_start(self, tool):
        self.rows[tool["name"]] = self._activity("content-loading-symbolic", tool["name"], tool["args"])

    def ask_approval(self, tool, answer):
        d = Adw.AlertDialog(heading="Run Command?", body=tool["args"])
        d.add_response("deny", "_Deny")
        d.add_response("run", "_Run")
        d.set_response_appearance("run", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("run")
        d.set_close_response("deny")
        d.connect("response", lambda _d, r: answer(r == "run"))
        self.dialog = d
        d.present(self.widget)

    def teardown(self):
        if getattr(self, "dialog", None):
            self.dialog.force_close()

    def tool_end(self, tool, status, output):
        row, img = self.rows[tool["name"]]
        img.set_from_icon_name("object-select-symbolic" if status == "ok" else "action-unavailable-symbolic")
        row.set_subtitle(tool["args"] + ("\n→ " + output if output else "\n→ denied"))

    def text(self, chunk):
        self.reply.set_label(self.reply.get_label() + chunk)
        scroll_to_end(self.sw)

    def end_turn(self):
        pass


# ---------------------------------------------------------------- Variant C
class VariantC:
    """Tabs like Console/Text Editor: one tab per session, document-style transcript, approval in a bottom sheet."""

    name = "Tabs + document transcript"

    def __init__(self, app):
        self.app = app
        self.ctxs = {}
        self.tabs = Adw.TabView()
        self.tabbar = Adw.TabBar(view=self.tabs, autohide=False)
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        new = Gtk.Button(icon_name="tab-new-symbolic", tooltip_text="New Tab")
        new.connect("clicked", lambda _b: self.open_tab(None))
        hb.pack_start(new)

        # Resuming a past session: a searchable popover list, like Text Editor's "Open".
        pop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                          margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        pop_box.append(Gtk.SearchEntry(placeholder_text="Search sessions"))
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("navigation-sidebar")
        self.popover = Gtk.Popover()
        for conv in CONVERSATIONS:
            row = Adw.ActionRow(title=conv["title"], subtitle=conv["when"], activatable=True)
            row.connect("activated", lambda _r, c=conv: (self.popover.popdown(), self.open_tab(c)))
            lb.append(row)
        pop_box.append(lb)
        pop_box.set_size_request(300, -1)
        self.popover.set_child(pop_box)
        sessions = Adw.SplitButton(label="Sessions", popover=self.popover, tooltip_text="Resume a Session")
        sessions.connect("clicked", lambda _b: self.popover.popup())
        hb.pack_start(sessions)
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main Menu"))
        tv.add_top_bar(hb)
        tv.add_top_bar(self.tabbar)
        tv.set_content(self.tabs)

        self.sheet_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                                 margin_top=18, margin_bottom=18, margin_start=18, margin_end=18)
        self.bottom = Adw.BottomSheet(content=tv, sheet=self.sheet_box, can_close=False)
        self.banner = Adw.Banner(title="Hermes is waiting for your approval", button_label="Review")
        self.banner.connect("button-clicked", lambda _b: self.bottom.set_open(True))
        tv.add_top_bar(self.banner)
        self.widget = self.bottom
        self.tabs.connect("notify::selected-page", self._tab_changed)
        self.open_tab(CONVERSATIONS[0])
        self.open_tab(CONVERSATIONS[1])
        self.tabs.set_selected_page(self.tabs.get_nth_page(0))

    def _tab_changed(self, *_):
        page = self.tabs.get_selected_page()
        if page:
            self.app.conversation = page.get_title()
            self.app.refresh_state()

    def open_tab(self, conv):
        title = conv["title"] if conv else "New Session"
        doc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                      margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
        sw = scrolled(Adw.Clamp(maximum_size=820, child=doc))
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.append(sw)

        composer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                           margin_top=6, margin_bottom=12, margin_start=24, margin_end=24)
        tv = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=8, bottom_margin=8,
                          left_margin=8, right_margin=8)
        tv.set_size_request(-1, 64)
        frame = Gtk.Frame(child=tv)
        composer.append(frame)
        row = Gtk.Box(spacing=6)
        dd = Gtk.DropDown.new_from_strings(MODELS)
        dd.set_selected(MODELS.index(self.app.model))
        dd.connect("notify::selected", lambda d, _p: self.app.set_model(MODELS[d.get_selected()]))
        row.append(dd)
        row.append(Gtk.Box(hexpand=True))
        row.append(label("Ctrl+Enter to send", "dim-label", "caption", wrap=False))
        send = Gtk.Button(label="_Send", use_underline=True)
        send.add_css_class("suggested-action")
        row.append(send)
        composer.append(row)
        outer.append(Adw.Clamp(maximum_size=820, child=composer))

        page = self.tabs.append(outer)
        page.set_title(title)
        ctx = {"doc": doc, "sw": sw, "page": page}
        self.ctxs[page] = ctx

        def do_send(*_):
            buf = tv.get_buffer()
            text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip()
            buf.set_text("")
            self.ctx = ctx
            self.app.hermes.run(self, text or "Run the tests in Budha")
        send.connect("clicked", do_send)
        ctx["send"] = do_send
        self.tabs.set_selected_page(page)
        self.ctx = ctx
        if conv:
            for turn in conv["turns"]:
                replay(self, turn)
        return page

    def begin_turn(self, text):
        doc = self.ctx["doc"]
        if doc.get_first_child():
            doc.append(Gtk.Separator(margin_top=12, margin_bottom=12))
        doc.append(label("You", "heading"))
        doc.append(label(text, selectable=True))
        doc.append(label("Hermes", "heading", "accent"))
        self.reason = None
        self.reply = None
        self.blocks = {}
        self.ctx["page"].set_loading(True)

    def reasoning(self, chunk):
        if not self.reason:
            self.reason = label("", "dim-label", selectable=True)
            self.reason.set_markup("")
            self.ctx["doc"].append(self.reason)
        self.reason.set_label(self.reason.get_label() + chunk)

    def tool_start(self, tool):
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        frame.add_css_class("card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4,
                        margin_top=10, margin_bottom=10, margin_start=12, margin_end=12)
        head = label(f"$ {tool['name']} {tool['args']}", "monospace", "heading")
        out = label("running…", "monospace", "dim-label", selectable=True)
        inner.append(head)
        inner.append(out)
        frame.append(inner)
        self.ctx["doc"].append(frame)
        self.blocks[tool["name"]] = out
        scroll_to_end(self.ctx["sw"])

    def ask_approval(self, tool, answer):
        while child := self.sheet_box.get_first_child():
            self.sheet_box.remove(child)
        self.sheet_box.append(label("Allow Hermes to run this command?", "title-3"))
        self.sheet_box.append(label(tool["args"], "monospace", "card"))
        self.sheet_box.append(label("It runs on your computer with your permissions.", "dim-label"))
        row = Gtk.Box(spacing=6, homogeneous=True)
        deny = Gtk.Button(label="_Deny", use_underline=True)
        allow = Gtk.Button(label="_Run", use_underline=True)
        allow.add_css_class("suggested-action")
        row.append(deny)
        row.append(allow)
        self.sheet_box.append(row)
        self.ctx["page"].set_needs_attention(True)
        self.banner.set_revealed(True)
        self.bottom.set_open(True)

        def pick(ok):
            self.bottom.set_open(False)
            self.banner.set_revealed(False)
            self.ctx["page"].set_needs_attention(False)
            answer(ok)
        deny.connect("clicked", lambda _b: pick(False))
        allow.connect("clicked", lambda _b: pick(True))

    def tool_end(self, tool, status, output):
        out = self.blocks[tool["name"]]
        out.set_label(output if status == "ok" else "denied by you")

    def text(self, chunk):
        if not self.reply:
            self.reply = label("", selectable=True)
            self.ctx["doc"].append(self.reply)
        self.reply.set_label(self.reply.get_label() + chunk)
        scroll_to_end(self.ctx["sw"])

    def end_turn(self):
        self.ctx["page"].set_loading(False)


VARIANTS = {"A": VariantA, "B": VariantB, "C": VariantC}


class App(Adw.Application):
    def __init__(self, variant, shots):
        super().__init__(application_id="io.github.Paragraph1148.Budha.Prototype")
        self.variant = variant
        self.shots = shots
        self.model = MODELS[0]
        self.conversation = ""
        self.hermes = FakeHermes(self.refresh_state)

    def set_model(self, model):
        self.model = model
        self.refresh_state()

    def do_activate(self):
        self.win = Adw.ApplicationWindow(application=self, default_width=1100, default_height=720,
                                         title="Budha (prototype)")
        self.overlay = Gtk.Overlay()
        self.win.set_content(self.overlay)

        # The floating switcher: deliberately not part of the design being judged.
        pill = Gtk.Box(spacing=6, halign=Gtk.Align.END, valign=Gtk.Align.START, margin_top=56, margin_end=12)
        pill.add_css_class("osd")
        pill.add_css_class("toolbar")
        prev_b = Gtk.Button(icon_name="go-previous-symbolic", tooltip_text="Previous variant (Alt+Left)")
        next_b = Gtk.Button(icon_name="go-next-symbolic", tooltip_text="Next variant (Alt+Right)")
        self.pill_label = label("", wrap=False, xalign=0.5)
        self.state_label = label("", "caption", wrap=False, xalign=0.5)
        mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        mid.append(self.pill_label)
        mid.append(self.state_label)
        prev_b.connect("clicked", lambda _b: self.cycle(-1))
        next_b.connect("clicked", lambda _b: self.cycle(1))
        pill.append(prev_b)
        pill.append(mid)
        pill.append(next_b)
        self.overlay.add_overlay(pill)

        # Alt+arrows, so plain arrows still work in the message entry.
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.win.add_controller(keys)

        self.show_variant(self.variant)
        self.win.present()
        if self.shots:
            GLib.timeout_add(800, self.screenshot_tour)

    def on_key(self, _c, keyval, _code, state):
        if state & Gdk.ModifierType.ALT_MASK:
            if keyval == Gdk.KEY_Left:
                self.cycle(-1)
                return True
            if keyval == Gdk.KEY_Right:
                self.cycle(1)
                return True
        return False

    def cycle(self, step):
        keys = list(VARIANTS)
        self.show_variant(keys[(keys.index(self.variant) + step) % len(keys)])

    def show_variant(self, key):
        self.hermes.cancel()
        if hasattr(getattr(self, "view", None), "teardown"):
            self.view.teardown()
        self.variant = key
        self.view = VARIANTS[key](self)
        self.overlay.set_child(self.view.widget)
        self.pill_label.set_markup(f"<b>{key}</b>  {VARIANTS[key].name}")
        self.refresh_state()

    def refresh_state(self):
        h = self.hermes
        status = "streaming" if h.streaming else "idle"
        if h.pending:
            status = f"waiting for approval: {h.pending['name']}"
        self.state_label.set_label(f"{self.conversation} · {self.model} · {status}")

    # --screenshot: renders each variant, then each with an approval pending.
    def screenshot_tour(self):
        import os
        os.makedirs(self.shots, exist_ok=True)
        self.hermes.fast = True
        h = self.hermes
        c_send = lambda: self.view.ctxs[self.view.tabs.get_selected_page()]["send"]()
        # Each step is an action, ("wait", condition) or ("snap", name).
        plan = [
            lambda: self.show_variant("A"), ("snap", "A1-transcript"),
            lambda: self.view.send(), ("wait", lambda: h.pending), ("snap", "A2-approval"),
            lambda: self.view.pick(True), ("wait", lambda: not h.streaming), ("snap", "A3-done"),
            lambda: self.show_variant("B"), ("snap", "B1-start-page"),
            lambda: self.view.open(CONVERSATIONS[0]), ("snap", "B2-transcript"),
            lambda: self.show_variant("B"),
            lambda: self.view.start("Run the tests in Budha"), ("wait", lambda: h.pending), ("snap", "B3-approval"),
            lambda: self.show_variant("C"), ("snap", "C1-transcript"),
            c_send, ("wait", lambda: h.pending), ("snap", "C2-approval"),
        ]

        def step():
            if not plan:
                self.quit()
                return False
            item = plan[0]
            if callable(item):
                item()
            elif item[0] == "wait":
                if not item[1]():
                    return True
            else:
                self._snap(os.path.join(self.shots, item[1] + ".png"))
            plan.pop(0)
            return True

        GLib.timeout_add(600, step)
        return False

    def _snap(self, path):
        w, h = self.win.get_width(), self.win.get_height()
        paintable = Gtk.WidgetPaintable(widget=self.win)
        snap = Gtk.Snapshot()
        paintable.snapshot(snap, w, h)
        node = snap.to_node()
        texture = self.win.get_renderer().render_texture(node, None)
        texture.save_to_png(path)
        print("saved", path)


if __name__ == "__main__":
    variant, shots = "A", None
    args = sys.argv[1:]
    if "--variant" in args:
        variant = args[args.index("--variant") + 1].upper()
    if "--screenshot" in args:
        shots = args[args.index("--screenshot") + 1]
    App(variant, shots).run([])

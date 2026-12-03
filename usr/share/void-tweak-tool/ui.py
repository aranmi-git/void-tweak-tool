# ============================================================
# Void Linux Tweak Tool - widget helpers shared by every page
# ============================================================
"""Small GTK4 building blocks so pages stay short and look the same."""

import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

import functions as fn  # noqa: E402

CSS = b"""
.vtt-title { font-size: 20pt; font-weight: 800; }
.vtt-subtitle { opacity: 0.75; }
.vtt-card {
  border-radius: 10px;
  padding: 14px 16px;
  background-color: alpha(currentColor, 0.045);
  border: 1px solid alpha(currentColor, 0.10);
}
.vtt-card-title { font-weight: 700; font-size: 12pt; }
.vtt-dim { opacity: 0.7; }
.vtt-mono { font-family: monospace; }
.vtt-pill { border-radius: 999px; padding: 2px 10px; font-size: 9pt; font-weight: 700; }
.vtt-ok   { background-color: alpha(#478061, 0.85); color: white; }
.vtt-warn { background-color: alpha(#c58a1b, 0.85); color: white; }
.vtt-bad  { background-color: alpha(#b33a3a, 0.85); color: white; }
.vtt-off  { background-color: alpha(currentColor, 0.15); }
.vtt-sidebar row { padding: 7px 12px; }
.vtt-sidebar-head { font-weight: 800; padding: 10px 12px 4px 12px; opacity: 0.6; font-size: 9pt; }
.vtt-toast {
  background-color: #233; color: white; border-radius: 8px; padding: 8px 16px; margin: 14px;
}
.vtt-log { font-family: monospace; font-size: 9.5pt; }
.vtt-banner { background-color: alpha(#c58a1b, 0.25); padding: 6px 12px; }
"""


# ── Threads ────────────────────────────────────────────────

def async_call(func, callback=None, *args):
    """Run func(*args) in a thread, then callback(result) on the GTK main loop."""
    def worker():
        try:
            result = func(*args)
        except Exception as err:  # never let a worker thread kill the app
            fn.log_error(f"background task failed: {err}")
            result = None
        if callback:
            GLib.idle_add(lambda: (callback(result), False)[1])
    threading.Thread(target=worker, daemon=True).start()


# ── Layout ─────────────────────────────────────────────────

def page(title, subtitle=""):
    """Scrollable page. Returns (outer_widget, content_box)."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_margin_top(18)
    box.set_margin_bottom(24)
    box.set_margin_start(24)
    box.set_margin_end(24)
    head = label(title, css="vtt-title")
    box.append(head)
    if subtitle:
        box.append(label(subtitle, css="vtt-subtitle", wrap=True))
    scrolled = Gtk.ScrolledWindow()
    scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scrolled.set_child(box)
    scrolled.set_vexpand(True)
    scrolled.set_hexpand(True)
    return scrolled, box


def label(text="", css=None, wrap=False, xalign=0.0, markup=False, selectable=False):
    """Left-aligned label."""
    widget = Gtk.Label()
    if markup:
        widget.set_markup(text)
    else:
        widget.set_text(text)
    widget.set_xalign(xalign)
    if wrap:
        widget.set_wrap(True)
        widget.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if selectable:
        widget.set_selectable(True)
    for name in (css.split() if css else []):
        widget.add_css_class(name)
    return widget


def section(parent, title, description=""):
    """Card with a bold heading. Returns the card's inner vbox."""
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    card.add_css_class("vtt-card")
    card.append(label(f"<b>{GLib.markup_escape_text(title)}</b>", css="vtt-card-title", markup=True))
    if description:
        card.append(label(description, css="vtt-dim", wrap=True))
    parent.append(card)
    return card


def row(title, subtitle="", *widgets):
    """Horizontal row: text on the left, widgets on the right."""
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    text.set_hexpand(True)
    text.set_valign(Gtk.Align.CENTER)
    text.append(label(title))
    if subtitle:
        text.append(label(subtitle, css="vtt-dim", wrap=True))
    box.append(text)
    for widget in widgets:
        if widget is not None:
            widget.set_valign(Gtk.Align.CENTER)
            box.append(widget)
    return box


def hbox(*widgets, spacing=8):
    """Horizontal box of widgets."""
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
    for widget in widgets:
        if widget is not None:
            box.append(widget)
    return box


def button(text, callback=None, css=None, tooltip=None):
    """Button; callback receives no arguments."""
    widget = Gtk.Button(label=text)
    if callback:
        widget.connect("clicked", lambda *_: callback())
    for name in (css.split() if css else []):
        widget.add_css_class(name)
    if tooltip:
        widget.set_tooltip_text(tooltip)
    return widget


def pill(text="", kind="off"):
    """Status pill label; kind is ok/warn/bad/off."""
    widget = label(text, css="vtt-pill")
    set_pill(widget, text, kind)
    widget.set_valign(Gtk.Align.CENTER)
    return widget


def set_pill(widget, text, kind):
    """Update a pill made by pill()."""
    for name in ("vtt-ok", "vtt-warn", "vtt-bad", "vtt-off"):
        widget.remove_css_class(name)
    widget.add_css_class("vtt-" + kind)
    widget.set_text(text)


def dropdown(items, selected=None):
    """Gtk.DropDown over a list of strings."""
    widget = Gtk.DropDown.new_from_strings(list(items) or [""])
    # a search box for long lists (timezones, keymaps): DropDown needs to know which property to match
    widget.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
    widget.set_enable_search(len(items) > 25)
    if selected in items:
        widget.set_selected(list(items).index(selected))
    return widget


def dropdown_value(widget):
    """Selected string of a dropdown made by dropdown()."""
    item = widget.get_selected_item()
    return item.get_string() if item else ""


def dropdown_set_items(widget, items, selected=None):
    """Replace a dropdown's strings."""
    model = Gtk.StringList.new(list(items) or [""])
    widget.set_model(model)
    widget.set_enable_search(len(items) > 25)
    if selected in items:
        widget.set_selected(list(items).index(selected))


def entry(text="", placeholder=""):
    """Single-line entry."""
    widget = Gtk.Entry()
    widget.set_text(text or "")
    widget.set_placeholder_text(placeholder)
    return widget


def text_view(text="", editable=False, mono=True):
    """Scrolled text view. Returns (scrolled, textview)."""
    view = Gtk.TextView()
    view.set_editable(editable)
    view.set_cursor_visible(editable)
    view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    view.get_buffer().set_text(text)
    if mono:
        view.add_css_class("vtt-log")
    scrolled = Gtk.ScrolledWindow()
    scrolled.set_child(view)
    scrolled.set_vexpand(True)
    scrolled.set_min_content_height(220)
    return scrolled, view


def flow():
    """FlowBox for grids of cards."""
    box = Gtk.FlowBox()
    box.set_selection_mode(Gtk.SelectionMode.NONE)
    box.set_homogeneous(True)
    box.set_min_children_per_line(1)
    box.set_max_children_per_line(3)
    box.set_row_spacing(12)
    box.set_column_spacing(12)
    return box


# ── Dialogs (hand-built: Gtk.MessageDialog is deprecated in GTK 4.10) ──

def _dialog_window(win, title, width=520):
    dialog = Gtk.Window(title=title, transient_for=win, modal=True)
    dialog.set_default_size(width, -1)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for side in ("top", "bottom", "start", "end"):
        getattr(box, f"set_margin_{side}")(18)
    dialog.set_child(box)
    return dialog, box


def confirm(win, title, message, on_yes, details=None, yes_label="Continue", destructive=False):
    """Ask before acting. details (str) shows the exact commands in an expander."""
    dialog, box = _dialog_window(win, title)
    box.append(label(f"<b>{GLib.markup_escape_text(title)}</b>", markup=True, css="vtt-card-title"))
    box.append(label(message, wrap=True))
    if details:
        expander = Gtk.Expander(label="Show exact commands")
        scrolled, _view = text_view(details)
        scrolled.set_min_content_height(160)
        expander.set_child(scrolled)
        box.append(expander)
    buttons = hbox()
    buttons.set_halign(Gtk.Align.END)
    cancel = button("Cancel", dialog.close)
    yes = button(yes_label, css="destructive-action" if destructive else "suggested-action")

    def _yes():
        dialog.close()
        on_yes()
    yes.connect("clicked", lambda *_: _yes())
    buttons.append(cancel)
    buttons.append(yes)
    box.append(buttons)
    dialog.present()


def message(win, title, text):
    """Information dialog with a single OK button."""
    dialog, box = _dialog_window(win, title)
    box.append(label(f"<b>{GLib.markup_escape_text(title)}</b>", markup=True, css="vtt-card-title"))
    box.append(label(text, wrap=True, selectable=True))
    ok = button("OK", dialog.close, css="suggested-action")
    ok.set_halign(Gtk.Align.END)
    box.append(ok)
    dialog.present()


def open_link(win, url):
    """Open url in the user's browser; if nothing can, show it with a Copy button."""
    def done(result):
        ok, _how = result or (False, "")
        if ok:
            win.notify("Opening in your browser…")
            return
        dialog, box = _dialog_window(win, "Open link", 480)
        box.append(label("No browser could be opened (Void does not install xdg-utils by default). "
                         "Copy the link, or install xdg-utils and a browser:", wrap=True))
        field = entry(url)
        field.set_editable(False)
        box.append(field)
        buttons = hbox()
        buttons.set_halign(Gtk.Align.END)
        copy = button("Copy link", css="suggested-action")

        def do_copy():
            dialog.get_clipboard().set(url)
            win.notify("Link copied")
            dialog.close()
        copy.connect("clicked", lambda *_: do_copy())
        buttons.append(button("Close", dialog.close))
        buttons.append(copy)
        box.append(buttons)
        dialog.present()
    win.notify("Opening…", 2)
    async_call(lambda: fn.open_url(url), done)


def show_text(win, title, text, width=760, height=520):
    """Read-only window with a block of text (logs, lists)."""
    dialog = Gtk.Window(title=title, transient_for=win, modal=False)
    dialog.set_default_size(width, height)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    for side in ("top", "bottom", "start", "end"):
        getattr(box, f"set_margin_{side}")(12)
    scrolled, _view = text_view(text)
    box.append(scrolled)
    close = button("Close", dialog.close)
    close.set_halign(Gtk.Align.END)
    box.append(close)
    dialog.set_child(box)
    dialog.present()


def ask_text(win, title, prompt, on_ok, initial="", placeholder=""):
    """Ask for a line of text."""
    dialog, box = _dialog_window(win, title, 420)
    box.append(label(prompt, wrap=True))
    field = entry(initial, placeholder)
    box.append(field)
    buttons = hbox()
    buttons.set_halign(Gtk.Align.END)
    ok = button("OK", css="suggested-action")

    def _ok():
        value = field.get_text().strip()
        dialog.close()
        if value:
            on_ok(value)
    ok.connect("clicked", lambda *_: _ok())
    field.connect("activate", lambda *_: _ok())
    buttons.append(button("Cancel", dialog.close))
    buttons.append(ok)
    box.append(buttons)
    dialog.present()


# ── Package bundle card (used by Desktop, Software, Drivers, Shells, Appearance…) ──

class PackageCard:
    """Card showing a set of packages, how many are installed, and Install/Remove buttons.

    post_install: extra shell lines run after installing (services, config).
    """

    def __init__(self, win, title, description, packages, post_install=None,
                 remove_packages=None, allow_remove=True, extra_widgets=None, pre_install=None, on_remove=None):
        self.win = win
        self.title = title
        self.packages = list(packages)
        self.post_install = post_install or []
        self.pre_install = pre_install  # list of (label, lines) or a callable returning one
        self.remove_packages = remove_packages or self.packages
        self.on_remove = on_remove  # replaces the plain package removal (desktops remove their sessions too)
        self.widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.widget.add_css_class("vtt-card")
        self.widget.set_hexpand(True)
        top = hbox()
        heading = label(f"<b>{GLib.markup_escape_text(title)}</b>", markup=True, css="vtt-card-title")
        heading.set_hexpand(True)
        self.status = pill("…")
        top.append(heading)
        top.append(self.status)
        self.widget.append(top)
        if description:
            self.widget.append(label(description, css="vtt-dim", wrap=True))
        pkgs = label(" ".join(self.packages), css="vtt-mono vtt-dim", wrap=True)
        pkgs.set_selectable(True)
        self.widget.append(pkgs)
        for extra in extra_widgets or []:
            self.widget.append(extra)
        buttons = hbox()
        buttons.set_halign(Gtk.Align.END)
        buttons.set_vexpand(True)
        buttons.set_valign(Gtk.Align.END)
        self.install_button = button("Install", self.install, css="suggested-action")
        buttons.append(self.install_button)
        self.remove_button = None
        if allow_remove:
            self.remove_button = button("Remove", self.remove)
            buttons.append(self.remove_button)
        self.widget.append(buttons)
        self.refresh()

    def refresh(self):
        """Update the installed count."""
        have = fn.count_installed(self.packages)
        total = len(self.packages)
        if have == total:
            set_pill(self.status, "installed", "ok")
            self.install_button.set_label("Reinstall / repair")
        elif have:
            set_pill(self.status, f"{have}/{total} installed", "warn")
            self.install_button.set_label("Install missing")
        else:
            set_pill(self.status, "not installed", "off")
            self.install_button.set_label("Install")
        if self.remove_button:
            self.remove_button.set_sensitive(have > 0)

    def install(self):
        """Install the bundle through the task runner."""
        import runner
        pre = self.pre_install() if callable(self.pre_install) else (self.pre_install or [])
        steps = list(pre) + [(f"Install {self.title}", [fn.xi(self.packages)])]
        if self.post_install:
            steps.append(("Configure", self.post_install))
        runner.run_task(self.win, f"Install {self.title}", steps, on_done=lambda ok: self.refresh())

    def remove(self):
        """Remove the bundle's installed packages."""
        import runner
        if self.on_remove:
            self.on_remove()
            return
        installed = [x for x in self.remove_packages if fn.is_installed(x)]
        if not installed:
            return
        runner.run_task(
            self.win, f"Remove {self.title}",
            [(f"Remove {' '.join(installed)}", [fn.xr(installed)])],
            on_done=lambda ok: self.refresh(), destructive=True,
        )

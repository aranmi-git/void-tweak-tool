# ============================================================
# Void Linux Tweak Tool - main window
# ============================================================
"""Window, sidebar and lazy page loading."""

import importlib
import time
import traceback

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import functions as fn  # noqa: E402
import ui  # noqa: E402

# (id, sidebar title, module). Status first, the rest alphabetical.
PAGES = [
    ("status", "Status", "status_gui"),
    ("appearance", "Appearance", "appearance_gui"),
    ("desktop", "Desktop", "desktop_gui"),
    ("dotfiles", "Dotfiles", "dotfiles_gui"),
    ("dm", "Display manager", "display_manager_gui"),
    ("drivers", "Drivers", "drivers_gui"),
    ("kernels", "Kernels", "kernel_gui"),
    ("locale", "Locale & time", "locale_gui"),
    ("logging", "Logging", "logging_gui"),
    ("maintenance", "Maintenance", "maintenance_gui"),
    ("network", "Network", "network_gui"),
    ("packages", "Packages", "packages_gui"),
    ("performance", "Performance", "performance_gui"),
    ("repos", "Repositories", "repos_gui"),
    ("rices", "Rices", "rices_gui"),
    ("services", "Services", "services_gui"),
    ("shells", "Shells", "shell_gui"),
    ("software", "Software", "software_gui"),
    ("users", "Users & groups", "users_gui"),
    ("wallpapers", "Wallpapers", "wallpapers_gui"),
]


class MainWindow(Gtk.ApplicationWindow):
    """The tweak tool window."""

    def __init__(self, app, start_page=None):
        super().__init__(application=app, title=fn.APP_NAME)
        self.set_default_size(1180, 780)
        self.set_icon_name("void-tweak-tool")
        self._built = {}
        self._refreshed = {}      # page id -> (task generation, time) of its last refresh
        self.task_generation = 0  # bumped by the runner after every task
        self._toast_source = None

        provider = Gtk.CssProvider()
        provider.load_from_data(ui.CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        header = Gtk.HeaderBar()
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        title_box.append(ui.label(f"<b>{fn.APP_NAME}</b>", markup=True, xalign=0.5))
        release = fn.os_release().get("PRETTY_NAME", "Linux")
        sub = f"{release} · {fn.libc_name()} · {fn.os.uname().machine} · user {fn.sudo_username}"
        title_box.append(ui.label(sub, css="vtt-dim", xalign=0.5))
        header.set_title_widget(title_box)
        about = Gtk.Button(icon_name="help-about-symbolic")
        about.set_tooltip_text("About")
        about.connect("clicked", lambda *_: self.show_about())
        header.pack_end(about)
        self.set_titlebar(header)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        if not fn.is_void():
            outer.append(self._banner("This system does not identify as Void Linux. "
                                      "Pages will show, but commands assume xbps and runit."))
        if not fn.is_root():
            outer.append(self._banner("Running without root: you can look around, "
                                      "but changes are disabled. Start via 'void-tweak-tool' to get a polkit prompt."))

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        body.set_vexpand(True)
        outer.append(body)

        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side.set_size_request(220, -1)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Find a page")
        for side_name in ("top", "start", "end"):
            getattr(self.search, f"set_margin_{side_name}")(8)
        self.search.connect("search-changed", lambda *_: self.sidebar.invalidate_filter())
        side.append(self.search)
        self.sidebar = Gtk.ListBox()
        self.sidebar.add_css_class("navigation-sidebar")
        self.sidebar.add_css_class("vtt-sidebar")
        self.sidebar.set_filter_func(self._filter)
        for page_id, title, _module in PAGES:
            row = Gtk.ListBoxRow()
            row.page_id = page_id
            row.page_title = title
            row.set_child(ui.label(title))
            self.sidebar.append(row)
        self.sidebar.connect("row-selected", self._on_row)
        side_scroll = Gtk.ScrolledWindow()
        side_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        side_scroll.set_child(self.sidebar)
        side_scroll.set_vexpand(True)
        side.append(side_scroll)
        side.append(ui.label(f"v{fn.VERSION}", css="vtt-dim", xalign=0.5))
        body.append(side)
        body.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))

        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        overlay.set_child(self.stack)
        self.toast = ui.label("", css="vtt-toast", xalign=0.5)
        self.toast_revealer = Gtk.Revealer()
        self.toast_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        self.toast_revealer.set_child(self.toast)
        self.toast_revealer.set_halign(Gtk.Align.CENTER)
        self.toast_revealer.set_valign(Gtk.Align.END)
        overlay.add_overlay(self.toast_revealer)
        body.append(overlay)
        self.set_child(outer)

        start = start_page if start_page in [x[0] for x in PAGES] else "status"
        index = [x[0] for x in PAGES].index(start)
        self.sidebar.select_row(self.sidebar.get_row_at_index(index))

    @staticmethod
    def _banner(text):
        banner = ui.label(text, css="vtt-banner", wrap=True)
        return banner

    def _filter(self, row):
        term = self.search.get_text().strip().lower()
        return not term or term in row.page_title.lower() or term in row.page_id

    def _on_row(self, _box, row):
        if row is None:
            return
        self.show_page(row.page_id)

    def show_page(self, page_id):
        """Build the page on first visit, then show it."""
        module_name = next(x[2] for x in PAGES if x[0] == page_id)
        if page_id not in self._built:
            fn.log_debug(f"building page {page_id}")
            try:
                module = importlib.import_module(module_name)
                widget = module.build(self)
            except Exception as err:
                fn.log_error(f"page {page_id} failed to build: {err}")
                traceback.print_exc()
                widget, box = ui.page("Page failed to load", str(err))
                box.append(ui.label(traceback.format_exc(), css="vtt-mono", wrap=True, selectable=True))
            self._built[page_id] = widget
            self.stack.add_named(widget, page_id)
            self._refreshed[page_id] = (self.task_generation, time.monotonic())
        else:
            widget = self._built[page_id]
            refresh = getattr(widget, "vtt_refresh", None)
            generation, when = self._refreshed.get(page_id, (-1, 0))
            if callable(refresh) and (generation != self.task_generation or time.monotonic() - when > 60):
                self._refreshed[page_id] = (self.task_generation, time.monotonic())
                refresh()
        self.stack.set_visible_child_name(page_id)

    def notify(self, text, seconds=4):
        """Short toast at the bottom of the window."""
        self.toast.set_text(text)
        self.toast_revealer.set_reveal_child(True)
        if self._toast_source:
            GLib.source_remove(self._toast_source)

        def hide():
            self.toast_revealer.set_reveal_child(False)
            self._toast_source = None
            return False
        self._toast_source = GLib.timeout_add_seconds(seconds, hide)

    def show_about(self):
        """About dialog."""
        dialog = Gtk.AboutDialog(transient_for=self, modal=True)
        dialog.set_program_name(fn.APP_NAME)
        dialog.set_version(fn.VERSION)
        dialog.set_logo_icon_name("void-tweak-tool")
        dialog.set_comments("Configure and maintain Void Linux: xbps, runit, kernels, desktops and more.\n\n"
                            "A Void Linux remake of ArchLinux Tweak Tool by Erik Dubois, "
                            "Brad Heffernan and Cameron Percival.\n\n"
                            "Not an official Void Linux project.")
        dialog.set_license_type(Gtk.License.GPL_3_0)
        dialog.present()

# ============================================================
# Void Linux Tweak Tool - Wallpapers page
# ============================================================
"""Browse, download and set wallpapers."""

import os
import threading

from gi.repository import Gdk, GLib, Gtk

import functions as fn
import runner
import ui
import wallpapers as wp

PAGE_SIZE = 48


def build(win):
    """Build the Wallpapers page."""
    outer, box = ui.page("Wallpapers", "Wallpapers bundled with the tool, packs you can download, and the ones "
                                       "your desktops installed. Pick one and set it for your desktop.")
    state = {"selected": None, "images": [], "shown": 0, "generation": 0, "collections": {}}

    # ── Current choice ──
    sec = ui.section(box, "Set wallpaper")
    top = ui.hbox(spacing=16)
    preview = Gtk.Picture()
    preview.set_size_request(384, 216)
    preview.set_content_fit(Gtk.ContentFit.COVER)
    frame = Gtk.Frame()
    frame.set_child(preview)
    top.append(frame)
    right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    right.set_hexpand(True)
    chosen = ui.label("Pick a wallpaper below.", css="vtt-mono vtt-dim", wrap=True, selectable=True)
    right.append(chosen)
    labels = [title for _k, title in wp.METHODS]
    detected = dict(wp.METHODS)[wp.detect_method()]
    labels[0] = f"Detect automatically ({detected})"
    method_combo = ui.dropdown(labels)
    right.append(ui.row("Desktop", "How the wallpaper is applied.", method_combo))
    set_btn = ui.button("Set as wallpaper", lambda: apply(), css="suggested-action")
    login_btn = ui.button("Use for login screen", lambda: login())
    login_btn.set_tooltip_text("LightDM GTK greeter background")
    buttons = ui.hbox(login_btn, set_btn)
    buttons.set_halign(Gtk.Align.END)
    right.append(buttons)
    right.append(ui.label(f"Window manager configs from the Dotfiles page load ~/{wp.USER_LINK}, which always "
                          "points at the wallpaper you set here.", css="vtt-dim", wrap=True))
    top.append(right)
    sec.append(top)

    # ── Browser ──
    bsec = ui.section(box, "Browse")
    coll_combo = ui.dropdown(["(loading…)"])
    coll_combo.set_hexpand(True)
    count = ui.label("", css="vtt-dim")
    bsec.append(ui.hbox(coll_combo, count, ui.button("Reload", lambda: load_collections())))
    grid = Gtk.FlowBox()
    grid.set_selection_mode(Gtk.SelectionMode.SINGLE)
    grid.set_homogeneous(True)
    grid.set_max_children_per_line(6)
    grid.set_min_children_per_line(4)
    grid.set_row_spacing(8)
    grid.set_column_spacing(8)
    grid.connect("child-activated", lambda _g, child: select(child.vtt_path))
    grid.connect("selected-children-changed", lambda g: g.get_selected_children() and
                 select(g.get_selected_children()[0].vtt_path))
    bsec.append(grid)
    more_btn = ui.button("Show more", lambda: show_more())
    more_btn.set_halign(Gtk.Align.CENTER)
    bsec.append(more_btn)

    # ── Download packs ──
    dsec = ui.section(box, "Download packs",
                      "Downloaded from each pack's own repository into /usr/share/backgrounds. Only the folders "
                      "listed are fetched. Check the license before you share them.")
    pack_rows = {}
    for pack_id, title, url, _patterns, lic, note in wp.DOWNLOAD_PACKS:
        status = ui.pill()
        res_combo = ui.dropdown(wp.RESOLUTIONS) if "{res}" in " ".join(_patterns) else None
        get_btn = ui.button("Download", lambda p=pack_id: download(p), css="suggested-action")
        del_btn = ui.button("Delete", lambda p=pack_id: remove_pack(p))
        widgets = [status] + ([res_combo] if res_combo else []) + [del_btn, get_btn]
        dsec.append(ui.row(title, f"{note}\n{url}\nLicense: {lic}", *widgets))
        pack_rows[pack_id] = (status, res_combo, get_btn, del_btn)

    # ── xbps packs ──
    xsec = ui.section(box, "From the Void repositories")
    xgrid = ui.flow()
    xsec.append(xgrid)
    cards = [ui.PackageCard(win, t, d, p) for t, p, d in wp.XBPS_PACKS]
    tsec = ui.section(box, "Wallpaper tools")
    tgrid = ui.flow()
    tsec.append(tgrid)
    tools = [ui.PackageCard(win, t, d, p) for t, p, d in wp.TOOLS]
    for card in cards:
        xgrid.append(card.widget)
    for card in tools:
        tgrid.append(card.widget)

    # ── behaviour ──
    def select(path):
        state["selected"] = path
        chosen.set_text(path)

        def show_preview(thumb):
            if state["selected"] != path or not thumb:
                return
            try:
                preview.set_paintable(Gdk.Texture.new_from_filename(thumb))
            except GLib.Error:
                preview.set_paintable(None)
        ui.async_call(lambda: wp.thumbnail(path, 768, 432), show_preview)

    def apply():
        path = state["selected"]
        if not path:
            win.notify("Pick a wallpaper first")
            return
        method = wp.METHODS[method_combo.get_selected()][0]

        def work():
            return wp.set_wallpaper(path, method)

        def done(result):
            ok, msg = result or (False, "failed")
            (win.notify if ok else (lambda m: ui.message(win, "Wallpaper not set", m)))(msg)
        ui.async_call(work, done)

    def login():
        path = state["selected"]
        if not path:
            win.notify("Pick a wallpaper first")
            return
        if not fn.is_installed("lightdm-gtk-greeter"):
            ui.message(win, "LightDM GTK greeter not installed",
                       "This sets the background of the LightDM GTK greeter. Other login screens use their "
                       "theme's own background.")
            return
        runner.run_task(win, "Login screen background", wp.login_background_steps(path))

    def load_collections():
        def done(colls):
            state["collections"] = colls or {}
            names = list(state["collections"]) or ["(no wallpapers found)"]
            ui.dropdown_set_items(coll_combo, names)
            coll_combo.set_selected(0)
            show_collection()
        ui.async_call(wp.collections, done)

    def show_collection():
        name = ui.dropdown_value(coll_combo)
        state["images"] = state["collections"].get(name, [])
        state["shown"] = 0
        state["generation"] += 1
        child = grid.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            grid.remove(child)
            child = nxt
        count.set_text(f"{len(state['images'])} images")
        show_more()
        if state["images"] and not state["selected"]:
            default = [x for x in state["images"] if x.endswith("vtt-void-green.jpg")]
            select((default or state["images"])[0])

    def show_more():
        start = state["shown"]
        batch = state["images"][start:start + PAGE_SIZE]
        state["shown"] = start + len(batch)
        more_btn.set_visible(state["shown"] < len(state["images"]))
        generation = state["generation"]
        pictures = []
        for path in batch:
            pic = Gtk.Picture()
            pic.set_size_request(160, 90)
            pic.set_can_shrink(True)
            pic.set_content_fit(Gtk.ContentFit.COVER)
            pic.set_tooltip_text(os.path.basename(path))
            child = Gtk.FlowBoxChild()
            child.set_child(pic)
            child.vtt_path = path
            grid.append(child)
            pictures.append((pic, path))

        def worker():
            for pic, path in pictures:
                if generation != state["generation"]:
                    return
                thumb = wp.thumbnail(path)
                if thumb:
                    GLib.idle_add(set_thumb, pic, thumb, generation)

        def set_thumb(pic, thumb, gen):
            if gen == state["generation"]:
                try:
                    pic.set_paintable(Gdk.Texture.new_from_filename(thumb))
                except GLib.Error:
                    pass
            return False
        threading.Thread(target=worker, daemon=True).start()

    coll_combo.connect("notify::selected", lambda *_: show_collection())

    def download(pack_id):
        _s, res_combo, _g, _d = pack_rows[pack_id]
        res = ui.dropdown_value(res_combo) if res_combo else "1920x1080"
        pack = next(p for p in wp.DOWNLOAD_PACKS if p[0] == pack_id)
        runner.run_task(win, f"Download {pack[1]} wallpapers", wp.pack_steps(pack_id, res),
                        message=f"Download {pack[1]} from {pack[2]}\ninto {wp.pack_dir(pack_id)}.\n\n"
                                f"License: {pack[4]}",
                        on_done=lambda ok: refresh())

    def remove_pack(pack_id):
        runner.run_task(win, "Delete wallpaper pack", wp.pack_remove_steps(pack_id), destructive=True,
                        on_done=lambda ok: refresh())

    def refresh():
        fn.invalidate_pkg_cache()
        for pack_id, (status, _res, get_btn, del_btn) in pack_rows.items():
            have = wp.pack_installed(pack_id)
            ui.set_pill(status, "downloaded" if have else "not downloaded", "ok" if have else "off")
            get_btn.set_label("Update" if have else "Download")
            del_btn.set_sensitive(have)
        for card in cards + tools:
            card.refresh()
        login_btn.set_sensitive(True)
        load_collections()

    outer.vtt_refresh = refresh
    refresh()
    return outer

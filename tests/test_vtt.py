#!/usr/bin/env python3
"""Unit tests for the logic modules. Run: python3 tests/test_vtt.py

They use VTT_ROOT=tests/fakeroot style trees built on the fly, never the real system.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = tempfile.mkdtemp(prefix="vtt-root-")
os.environ["VTT_ROOT"] = ROOT
os.environ["VTT_LIBC"] = "glibc"
sys.path.insert(0, os.path.join(HERE, "..", "usr", "share", "void-tweak-tool"))

import functions as fn  # noqa: E402
import locale_settings as ls  # noqa: E402
import performance as perf  # noqa: E402
import repos  # noqa: E402
import runner  # noqa: E402
import services  # noqa: E402


def write(path, text):
    full = os.path.join(ROOT, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
        handle.write(text)


def bash_ok(steps):
    """True when the generated task script parses with bash -n."""
    script = runner.build_script(steps)
    res = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
    if res.returncode != 0:
        print(script)
        print(res.stderr)
    return res.returncode == 0


class Parsers(unittest.TestCase):
    def test_split_pkgver(self):
        self.assertEqual(fn.split_pkgver("linux6.12-6.12.10_1"), ("linux6.12", "6.12.10_1"))
        self.assertEqual(fn.split_pkgver("xorg-minimal-1.0_4"), ("xorg-minimal", "1.0_4"))
        self.assertEqual(fn.split_pkgver("void-repo-nonfree-9_6"), ("void-repo-nonfree", "9_6"))

    def test_sv_status(self):
        self.assertEqual(services.parse_sv_status("run: sshd: (pid 123) 456s; run: log: (pid 1) 4s"),
                         ("run", "123", 456))
        self.assertEqual(services.parse_sv_status("down: tlp: 12s, normally up")[0], "down")
        self.assertEqual(services.parse_sv_status("")[0], "off")

    def test_kv(self):
        write("/etc/rc.conf", "# comment\n#KEYMAP=\"es\"\n#HARDWARECLOCK=\"UTC\"\n")
        fn.set_kv("/etc/rc.conf", "KEYMAP", "be-latin1")
        self.assertEqual(fn.get_kv("/etc/rc.conf", "KEYMAP"), "be-latin1")
        text = fn.read_file("/etc/rc.conf")
        self.assertLess(text.index('#KEYMAP="es"'), text.index('KEYMAP="be-latin1"'))
        fn.set_kv("/etc/rc.conf", "KEYMAP", "us")
        self.assertEqual(fn.read_file("/etc/rc.conf").count("\nKEYMAP="), 1)

    def test_ini(self):
        text = "[Seat:*]\n#autologin-user=\n#autologin-session=\n[XDMCPServer]\nenabled=false\n"
        out = fn.ini_set_text(text, "Seat:*", "autologin-user", "void")
        self.assertIn("#autologin-user=\nautologin-user=void\n", out)
        self.assertLess(out.index("autologin-user=void"), out.index("[XDMCPServer]"))
        off = fn.ini_set_text(out, "Seat:*", "autologin-user", None)
        self.assertNotIn("\nautologin-user=void", off)
        new = fn.ini_set_text("", "Settings", "gtk-theme-name", "Arc")
        self.assertEqual(new, "[Settings]\ngtk-theme-name=Arc\n")

    def test_locales(self):
        write("/etc/default/libc-locales", "# header\n#en_US.UTF-8 UTF-8\n#nl_BE.UTF-8 UTF-8\nde_DE.UTF-8 UTF-8\n")
        self.assertEqual(ls.enabled_locales(), ["de_DE.UTF-8"])
        out = ls.set_libc_locales_text(fn.read_file("/etc/default/libc-locales"), {"en_US.UTF-8", "nl_BE.UTF-8"})
        self.assertIn("\nen_US.UTF-8 UTF-8\n", out)
        self.assertIn("\n#de_DE.UTF-8 UTF-8", out)
        self.assertTrue(out.startswith("# header"))

    def test_mirrors(self):
        text = "EU\thttps://repo-fi.voidlinux.org/\tHelsinki, Finland\t1\n#c\nbad\tftp://x y\n"
        mirrors = repos.parse_mirror_list(text)
        self.assertEqual(mirrors[0]["url"], "https://repo-fi.voidlinux.org")
        self.assertEqual(mirrors[0]["location"], "Helsinki, Finland")
        self.assertEqual(len(mirrors), 1)
        bundled = repos.load_mirrors()
        self.assertGreater(len(bundled), 10)
        self.assertTrue(all(repos.valid_mirror(m["url"]) for m in bundled))

    def test_mirror_sed(self):
        steps = repos.set_mirror_steps("https://repo-de.voidlinux.org/")
        self.assertTrue(bash_ok(steps))
        sed_line = [line for line in steps[0][1] if "sed -E" in line][0]
        expr = sed_line.split("sed -E ", 1)[1].split(" \"$f\"")[0]
        res = subprocess.run(f"echo repository=https://repo-default.voidlinux.org/current/musl | sed -E {expr}",
                             shell=True, text=True, capture_output=True)
        self.assertEqual(res.stdout.strip(), "repository=https://repo-de.voidlinux.org/current/musl")
        with self.assertRaises(ValueError):
            repos.set_mirror_steps("https://evil|x")

    def test_configured_repositories_override(self):
        write("/usr/share/xbps.d/00-repository-main.conf", "repository=https://repo-default.voidlinux.org/current\n")
        write("/etc/xbps.d/00-repository-main.conf", "repository=https://repo-fi.voidlinux.org/current\n")
        self.assertEqual(fn.configured_repositories(), ["https://repo-fi.voidlinux.org/current"])
        self.assertEqual(repos.current_mirror(), "https://repo-fi.voidlinux.org")

    def test_zramen_conf(self):
        text = "#export ZRAM_COMP_ALGORITHM=lz4\n#export ZRAM_SIZE=25\n"
        out = perf.set_export_text(text, "ZRAM_SIZE", "50")
        self.assertIn("export ZRAM_SIZE=50", out)
        self.assertEqual(out.count("ZRAM_SIZE"), 1)

    def test_runit_paths(self):
        os.makedirs(os.path.join(ROOT, "etc/sv/sshd"), exist_ok=True)
        os.makedirs(os.path.join(ROOT, "var/service"), exist_ok=True)
        self.assertFalse(fn.service_enabled("sshd"))
        ok, _msg = fn.enable_service_now("sshd")
        self.assertTrue(ok)
        self.assertTrue(fn.service_enabled("sshd"))
        self.assertEqual(os.readlink(os.path.join(ROOT, "var/service/sshd")), "/etc/sv/sshd")
        fn.disable_service_now("sshd")
        self.assertFalse(fn.service_enabled("sshd"))
        self.assertFalse(fn.enable_service_now("nope")[0])


class Scripts(unittest.TestCase):
    """Every generated task script must at least be valid bash."""

    def test_all_builders(self):
        import display_manager as dm
        import kernel
        import network_gui
        import software_gui
        builders = [
            fn.sv_enable_cmd("sddm", start=False),
            fn.boot_action_shell("display-manager", ["rm -f /etc/runit/runsvdir/default/sddm"]),
            repos.reset_mirror_steps(),
            repos.repo_toggle_steps("void-repo-multilib", True),
            repos.repo_toggle_steps("void-repo-multilib", False),
            kernel.grub_cmdline_steps('quiet splash "x" | & mitigations=off'),
            kernel.install_steps("linux6.13"),
            kernel.remove_steps("linux6.6"),
            perf.zram_steps("50", "zstd"),
            perf.sysctl_steps({"vm.swappiness": "100"}),
            perf.fstrim_steps(True),
            perf.power_steps("tlp"),
            dm.set_default_steps("greetd"),
            dm.set_default_steps("lightdm"),
            network_gui.switch_steps("iwd"),
            network_gui.switch_steps("NetworkManager"),
            software_gui.xbps_src_setup_steps(),
            software_gui.xbps_src_build_steps("spotify"),
        ]
        for setup in services.quick_setups():
            builders.append(services.setup_steps(setup))
        for steps in builders:
            if steps and isinstance(steps[0], str):
                steps = [("step", steps)]
            self.assertTrue(bash_ok(steps), steps)

    def test_grub_cmdline_sanitised(self):
        import kernel
        steps = kernel.grub_cmdline_steps('quiet "evil" | rm -rf & x')
        text = " ".join(" ".join(lines) for _l, lines in steps)
        self.assertIn('GRUB_CMDLINE_LINUX_DEFAULT="quiet evil  rm -rf  x"', text)

    def test_boot_action_runs(self):
        """Run the generated boot-action shell against a temp dir and execute the rc.local block."""
        tmp = tempfile.mkdtemp()
        lines = fn.boot_action_shell("t1", [f"touch {tmp}/ran"])
        script = "\n".join(lines).replace("/etc/void-tweak-tool/boot.d", f"{tmp}/boot.d") \
                                 .replace("/etc/rc.local", f"{tmp}/rc.local")
        subprocess.run(["bash", "-e", "-c", script], check=True, capture_output=True)
        subprocess.run(["sh", f"{tmp}/rc.local"], check=True)
        self.assertTrue(os.path.exists(f"{tmp}/ran"))
        self.assertFalse(os.path.exists(f"{tmp}/boot.d/t1.sh"))
        # a second queue must not add a second rc.local block
        subprocess.run(["bash", "-e", "-c", script], check=True, capture_output=True)
        with open(f"{tmp}/rc.local", encoding="utf-8") as handle:
            self.assertEqual(handle.read().count("void-tweak-tool boot actions >>>"), 1)
        shutil.rmtree(tmp)


class Personalisation(unittest.TestCase):
    """Wallpapers, dotfiles and GRUB themes (no network needed)."""

    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="vtt-home-")
        cls._user_home = fn.user_home
        fn.user_home = lambda _user=None: cls.home
        fn.sudo_username = "root"

    @classmethod
    def tearDownClass(cls):
        fn.user_home = cls._user_home
        shutil.rmtree(cls.home, ignore_errors=True)

    def test_catalogue_complete(self):
        import dotfiles_data as data
        for scheme, (_src, apps) in data.SCHEMES.items():
            self.assertTrue(apps, scheme)
            for app, urls in apps.items():
                self.assertIn(app, data.APPS)
                self.assertTrue(all(u.startswith("https://raw.githubusercontent.com/") for u in urls))
        for rel in data.WALLPAPER_HOOKS:
            self.assertTrue(any(rel == dest for _p, files in data.STARTERS.values() for _c, dest, _x in files), rel)

    def test_alacritty_import(self):
        import dotfiles as df
        theme = "/h/.config/alacritty/themes/vtt-theme.toml"
        self.assertEqual(df.alacritty_import("", theme), f'[general]\nimport = ["{theme}"]\n\n')
        out = df.alacritty_import('[general]\nlive_config_reload = true\n', theme)
        self.assertIn(f'[general]\nimport = ["{theme}"]', out)
        out = df.alacritty_import('[general]\nimport = ["a.toml"]\n', theme)
        self.assertIn(f'import = ["a.toml", "{theme}"]', out)
        self.assertEqual(df.alacritty_import(out, theme), out)

    def test_foot_filter(self):
        import dotfiles as df
        text = "[main]\nfont=x\n[colors-dark]\nbackground=000000\n[cursor]\ncolor=1 2\n[csd]\nsize=0\n"
        out = df.foot_colors_only(text)
        self.assertNotIn("font=x", out)
        self.assertNotIn("[csd]", out)
        self.assertIn("background=000000", out)
        self.assertIn("[cursor]", out)

    def test_ensure_line(self):
        import dotfiles as df
        path = os.path.join(self.home, ".config/btop/btop.conf")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('color_theme = "Default"\nupdate_ms = 2000\n')
        df.ensure_line(path, 'color_theme = "vtt"', pattern=r"^\s*color_theme\s*=")
        text = open(path, encoding="utf-8").read()
        self.assertEqual(text.count("color_theme"), 1)
        self.assertIn("update_ms = 2000", text)
        self.assertFalse(df.ensure_line(path, 'color_theme = "vtt"', pattern=r"^\s*color_theme\s*="))

    def test_starter_copy_with_hook(self):
        import dotfiles as df
        write("/etc/i3/config", "# i3 config\nbindsym $mod+Return exec i3-sensible-terminal\n")
        written = df.copy_starter("i3", wallpaper_hook=True)
        self.assertEqual(written, [os.path.join(self.home, ".config/i3/config")])
        text = open(written[0], encoding="utf-8").read()
        self.assertIn("feh --no-fehbg --bg-fill ~/.local/share/void-tweak-tool/wallpaper", text)
        df.copy_starter("i3", wallpaper_hook=True)  # second copy: backup made, hook not doubled
        self.assertEqual(open(written[0], encoding="utf-8").read().count("feh --no-fehbg"), 1)
        self.assertTrue(df.list_user_backups())

    def test_wallpaper_collections_and_link(self):
        import wallpapers as wp
        found = wp.collections()
        self.assertIn("Void Linux Tweak Tool: vtt-originals", found)
        self.assertGreaterEqual(len(found["Void Linux Tweak Tool: vtt-originals"]), 11)
        every = [x for images in found.values() for x in images]
        self.assertEqual(len(every), len({os.path.realpath(x) for x in every}))
        image = found["Void Linux Tweak Tool: vtt-originals"][0]
        link = wp.update_link(image)
        self.assertEqual(os.readlink(link), image)
        for method, _title in wp.METHODS[1:]:
            cmd, _detach, _pkg = wp.method_command(method, image)
            self.assertTrue(cmd)

    def test_pack_and_grub_scripts(self):
        import grub_themes
        import wallpapers as wp
        from dotfiles_data import GRUB_THEMES
        for pack in wp.DOWNLOAD_PACKS:
            steps = wp.pack_steps(pack[0], "2560x1440")
            self.assertTrue(bash_ok(steps))
            self.assertNotIn("{res}", runner.build_script(steps))
        rose = [p for p in wp.DOWNLOAD_PACKS if p[0] == "rose-pine"][0]
        self.assertFalse(any(x in " ".join(rose[3]) for x in ("anime", "manga", "minecraft")))
        for title, *_rest in GRUB_THEMES:
            self.assertTrue(bash_ok(grub_themes.install_steps(title)))
        self.assertTrue(bash_ok(grub_themes.disable_steps()))
        self.assertTrue(bash_ok(wp.login_background_steps("/usr/share/x y/a.png")))


class Rices(unittest.TestCase):
    """Layout reading for rice repositories (pure, no network)."""

    def plan(self, files, target, repo="me/dots"):
        import rices
        return rices.plan_from_files(files, target, repo, "/h", "/co")

    def dests(self, result):
        return {d for _s, d in result["copies"]}

    def test_catalogue(self):
        from rices_data import DEPMAP, RICES, TARGETS
        self.assertEqual(set(RICES), set(TARGETS))
        for rows in RICES.values():
            self.assertLessEqual(len(rows), 5)
            self.assertEqual([r["stars"] for r in rows], sorted((r["stars"] for r in rows), reverse=True))
            for row in rows:
                self.assertGreaterEqual(row["pushed"], "2025-12-02", row["repo"])
        self.assertTrue(all(isinstance(v, list) for v in DEPMAP.values()))

    def test_home_mirror(self):
        files = [".config/sway/config", ".config/waybar/config", ".zshrc", ".gitignore", "README.md",
                 "wallpapers/a.png", ".local/bin/tool"]
        result = self.plan(files, "sway")
        self.assertEqual(self.dests(result), {"/h/.config/sway", "/h/.config/waybar", "/h/.zshrc",
                                              "/h/Pictures/Wallpapers/dots/wallpapers", "/h/.local/bin/tool"})
        self.assertIn("Waybar", result["packages"])
        self.assertEqual(result["packages"][0], "sway")

    def test_config_root_and_variants(self):
        files = ["config/bspwm/bspwmrc", "config/polybar/config.ini", "screenshots/1.png", "install.sh"]
        result = self.plan(files, "bspwm")
        self.assertEqual(self.dests(result), {"/h/.config/bspwm", "/h/.config/polybar"})
        self.assertTrue(any("install script" in w for w in result["warnings"]))
        variants = ["kde/.config/plasma-org.kde.plasma.desktop-appletsrc", "kde/.config/kdeglobals",
                    "niri/.config/niri/config.kdl", "shell/.config/fish/config.fish"]
        result = self.plan(variants, "niri")
        self.assertEqual(self.dests(result), {"/h/.config/niri", "/h/.config/fish"})

    def test_other_desktops_not_installed(self):
        files = [".config/sway/config", ".config/bspwm/bspwmrc", ".config/i3/config", ".config/i3status/config"]
        packages = self.plan(files, "sway")["packages"]
        self.assertNotIn("bspwm", packages)
        self.assertNotIn("i3", packages)
        self.assertIn("i3status", packages)

    def test_theme_pack_and_dconf(self):
        files = ["gtk/Tahoe-Dark/gtk-3.0/gtk.css", "gtk/Tahoe-Dark/index.theme", "icons/Tahoe/index.theme",
                 "plasma/look-and-feel/org.x.dark/metadata.json", "schemes/Dark.colors", "dconf/gnome-all.dconf",
                 "config/etc/dracut.conf.d/x.conf"]
        result = self.plan(files, "gnome")
        self.assertEqual(self.dests(result), {"/h/.local/share/themes/Tahoe-Dark", "/h/.local/share/icons/Tahoe",
                                              "/h/.local/share/plasma/look-and-feel/org.x.dark",
                                              "/h/.local/share/color-schemes/Dark.colors"})
        self.assertEqual(result["dconf"], ["/co/dconf/gnome-all.dconf"])

    def test_wayfire_single_file(self):
        result = self.plan(["wayfire.ini", "mako/config", "README.md"], "wayfire")
        self.assertIn("/h/.config/wayfire.ini", self.dests(result))

    def test_scripts(self):
        import rices
        self.assertTrue(bash_ok(rices.download_steps("me/dots")))
        result = self.plan([".config/sway/config", "dconf/gnome.dconf"], "gnome")
        result["dconf"] = ["/co/dconf/gnome.dconf"]
        self.assertTrue(bash_ok(rices.install_steps("me/dots", result)))
        self.assertTrue(bash_ok(rices.restore_steps("me/dots")))

    def test_theme_variants_not_mixed_in(self):
        files = ["swayfx/.config/sway/config", "swayfx/.config/eww/eww.yuck", "zsh/.zshrc",
                 "themes/vibe/.config/sway/theme", "themes/vibe/.config/eww/colors.scss"]
        result = self.plan(files, "sway")
        srcs = {s for s, _d in result["copies"]}
        self.assertIn("/co/swayfx/.config/sway", srcs)
        self.assertFalse(any("themes/vibe" in x for x in srcs))


class RiceCheck(unittest.TestCase):
    """Compatibility check: programs, SwayFX, Arch paths, systemd, wallpapers (pure, temp files only)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="vtt-rice-")
        self.home = os.path.join(self.tmp, "home")
        self.co = os.path.join(self.tmp, "co")
        self.old = (fn.which, fn.repo_has, fn.user_home)
        fn.which = lambda name: None
        fn.repo_has = lambda name: name in {"swaybg", "mako", "foot", "polybar", "sxhkd"}
        fn.user_home = lambda user=None: self.home

    def tearDown(self):
        fn.which, fn.repo_has, fn.user_home = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, rel, text):
        full = os.path.join(self.co, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
        return full

    def test_sway_rice(self):
        import rice_check
        self.put(".config/sway/config", "blur enable\ncorner_radius 8\nexec waybar\nexec mako\n"
                 "exec /usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1\n"
                 "exec systemctl --user start foo\nexec_always swaybg -i ~/pics/wall.png\n"
                 "exec $HOME/bin/helper.sh\nexec $term\n")
        self.put("bin/helper.sh", "#!/bin/sh\n")
        plan = {"copies": [(os.path.join(self.co, ".config/sway"), self.home + "/.config/sway")]}
        files = [".config/sway/config", "bin/helper.sh"]
        result = rice_check.check(plan, "sway", files, self.co, self.home)
        self.assertEqual(result["swap"], ("sway", "swayfx"))
        self.assertTrue({"Waybar", "mako", "swaybg", "polkit-gnome"} <= set(result["packages"]))
        self.assertIn((os.path.join(self.co, "bin/helper.sh"), self.home + "/bin/helper.sh"),
                      result["extra_copies"])
        olds = {o for _d, o, _n in result["patches"]}
        self.assertTrue({"COMMENT:systemctl", "~/pics/wall.png",
                         "/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1"} <= olds)
        self.assertEqual(result["problems"], [])
        self.assertEqual(rice_check.verdict(result)[0], "ok")
        # applying the patches edits the copied file, but never through a link
        shutil.copytree(os.path.join(self.co, ".config"), os.path.join(self.home, ".config"))
        self.assertTrue(rice_check.apply_patches(result["patches"]))
        with open(self.home + "/.config/sway/config", encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("# (systemd, not used on Void) exec systemctl", text)
        self.assertIn("exec /usr/libexec/polkit-gnome-authentication-agent-1", text)
        outside = self.put("outside.txt", "exec systemctl x\n")
        os.remove(self.home + "/.config/sway/config")
        os.symlink(outside, self.home + "/.config/sway/config")
        rice_check.apply_patches(result["patches"])
        with open(outside, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "exec systemctl x\n")

    def test_shell_noise_is_ignored(self):
        import rice_check
        self.put("bspwm/bspwmrc", "#!/bin/sh\nrun() { pgrep -x $1 || $@ & }\nrun polybar\nsxhkd &\n"
                 "cat <<EOF > /tmp/x\nsome words here\nEOF\ncase $1 in\n  a) foo ;;\nesac\n"
                 "exec 8>${cache}/lock\nmyscript --flag\n")
        plan = {"copies": [(os.path.join(self.co, "bspwm"), self.home + "/.config/bspwm")]}
        result = rice_check.check(plan, "bspwm", ["bspwm/bspwmrc"], self.co, self.home)
        self.assertEqual(result["problems"], [])
        self.assertIn("sxhkd", result["packages"])
        self.assertFalse(any("run" in n.split(": ")[-1].split(", ") for n in result["notes"]))  # a function
        self.assertTrue(any("myscript" in n for n in result["notes"]))
        self.assertFalse(any("EOF" in n or "some" in n for n in result["notes"]))

    def test_no_start_file(self):
        import rice_check
        plan = {"copies": [(os.path.join(self.co, "kitty"), self.home + "/.config/kitty")]}
        self.put("kitty/kitty.conf", "font_size 11\n")
        result = rice_check.check(plan, "sway", ["kitty/kitty.conf"], self.co, self.home)
        self.assertEqual(rice_check.verdict(result)[0], "bad")


class Sessions(unittest.TestCase):
    """Login screen entries and desktop removal."""

    def setUp(self):
        import sessions
        self.sessions = sessions
        mk = "[Desktop Entry]\nName={}\nExec={}\n"
        write("/usr/share/wayland-sessions/sway.desktop", mk.format("Sway", "sway"))
        write("/usr/share/wayland-sessions/void-install-sway.desktop",
              mk.format("Sway (Void session)", "/usr/local/bin/void-session sway"))
        write("/usr/share/xsessions/void-install-dwm.desktop",
              mk.format("dwm (Void session)", "/usr/local/bin/dwm-session"))
        write("/usr/share/xsessions/gone.desktop", mk.format("Gone", "not-a-real-program-xyz"))
        for prog in ("/usr/bin/sway", "/usr/local/bin/void-session", "/usr/local/bin/dwm-session"):
            write(prog, "#!/bin/sh\n")
        self.old = fn.is_installed
        fn.is_installed = lambda name: name in {"sway", "swaylock", "Waybar", "niri", "foot"}

    def tearDown(self):
        fn.is_installed = self.old
        for kind in ("xsessions", "wayland-sessions"):
            shutil.rmtree(os.path.join(ROOT, "usr/share", kind), ignore_errors=True)

    def test_entries(self):
        items = {e["file"]: e for e in self.sessions.entries({"/usr/share/wayland-sessions/sway.desktop": "sway"})}
        self.assertEqual(items["sway.desktop"]["owner"], "sway")
        self.assertEqual(items["void-install-sway.desktop"]["program"], "sway")
        self.assertEqual(items["void-install-sway.desktop"]["desktop"], "sway")
        self.assertIn("void-install.sh", self.sessions.origin(items["void-install-sway.desktop"]))
        self.assertFalse(items["void-install-dwm.desktop"]["broken"])
        self.assertTrue(items["gone.desktop"]["broken"])
        self.assertFalse(items["sway.desktop"]["broken"])

    def test_removal(self):
        installed = self.sessions.installed_desktops()
        self.assertEqual(set(installed), {"sway", "niri"})
        packages = self.sessions.removal_packages("sway", installed)
        self.assertIn("sway", packages)
        self.assertNotIn("Waybar", packages)  # niri uses it too
        self.assertNotIn("mesa-dri", packages)
        steps = self.sessions.remove_desktop_steps("sway", self.sessions.entries({}), installed)
        script = runner.build_script(steps)
        self.assertIn("void-install-sway.desktop", script)
        self.assertNotIn("dwm", script)
        self.assertTrue(bash_ok(steps))

    def test_hide_and_restore(self):
        item = {e["file"]: e for e in self.sessions.entries({"/usr/share/wayland-sessions/sway.desktop": "sway"})}
        hide = self.sessions.hide_lines(item["sway.desktop"])
        self.assertTrue(any("noextract=/usr/share/wayland-sessions/sway.desktop" in x for x in hide))
        self.assertFalse(any("noextract" in x for x in self.sessions.hide_lines(item["void-install-sway.desktop"])))
        restore = self.sessions.restore_lines("wayland-sessions", "sway.desktop")
        self.assertTrue(bash_ok([("hide", hide), ("restore", restore)]))


class Links(unittest.TestCase):
    def test_session_opener_pipe(self):
        import threading
        folder = tempfile.mkdtemp()
        fifo = os.path.join(folder, "open")
        os.mkfifo(fifo, 0o600)
        got = []
        reader = threading.Thread(target=lambda: got.append(open(fifo, encoding="utf-8").readline().strip()))
        reader.start()
        os.environ["VTT_OPEN_FIFO"] = fifo
        try:
            self.assertEqual(fn.open_url("https://github.com/folke/dot"), (True, "session"))
            reader.join(5)
            self.assertEqual(got, ["https://github.com/folke/dot"])
            self.assertFalse(fn.open_url("file:///etc/shadow")[0])
            self.assertFalse(fn.open_url("https://x.org/a b")[0])
        finally:
            del os.environ["VTT_OPEN_FIFO"]
            shutil.rmtree(folder)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)

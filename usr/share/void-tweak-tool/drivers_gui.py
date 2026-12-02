# ============================================================
# Void Linux Tweak Tool - Drivers page
# ============================================================
"""Graphics drivers, 32-bit graphics libraries, firmware and CPU microcode."""

import glob
import os

from gi.repository import Gtk

import functions as fn
import kernel
import repos
import ui

VENDORS = {"0x8086": "Intel", "0x1002": "AMD", "0x10de": "NVIDIA"}


def detect_gpus():
    """[(vendor, pci slot, device id)] for display controllers, read from /sys."""
    gpus = []
    for dev in sorted(glob.glob("/sys/bus/pci/devices/*")):
        cls = fn.read_file(os.path.join(dev, "class")).strip()
        if not cls.startswith("0x03"):
            continue
        vendor = fn.read_file(os.path.join(dev, "vendor")).strip()
        device = fn.read_file(os.path.join(dev, "device")).strip()
        gpus.append((VENDORS.get(vendor, vendor), os.path.basename(dev), device))
    return gpus


def gpu_names():
    """Readable names from lspci when available."""
    out = fn.output(["lspci", "-mm"]) if fn.which("lspci") else ""
    names = []
    for line in out.splitlines():
        parts = [x.strip('"') for x in line.split('" "')]
        if len(parts) >= 4 and any(k in parts[1] for k in ("VGA", "3D", "Display")):
            names.append(f"{parts[2]} {parts[3]}")
    return names


def cpu_vendor():
    """'Intel', 'AMD' or ''."""
    text = fn.read_file("/proc/cpuinfo")
    if "GenuineIntel" in text:
        return "Intel"
    if "AuthenticAMD" in text:
        return "AMD"
    return ""


def build(win):
    """Build the Drivers page."""
    outer, box = ui.page("Drivers", "Graphics drivers, Vulkan, video acceleration, firmware and microcode.")
    gpus = detect_gpus()
    vendors = {v for v, _s, _d in gpus}
    names = gpu_names()
    sec = ui.section(box, "Detected hardware")
    text = "\n".join(names) if names else "\n".join(f"{v} GPU at {s} (device {d})" for v, s, d in gpus)
    sec.append(ui.label(text or "No graphics card found in /sys (virtual machine?).", css="vtt-mono", wrap=True))
    sec.append(ui.label(f"CPU: {cpu_vendor() or 'unknown'} · libc: {fn.libc_name()}", css="vtt-dim"))

    glibc64 = fn.is_x86_64_glibc()
    rebuild = [line for _l, lines in kernel.initramfs_steps() for line in lines]

    def nonfree():
        return repos.ensure_repo_steps("void-repo-nonfree")

    def multilib(nonfree_too=False):
        def steps():
            pkgs = ["void-repo-multilib"] + (["void-repo-multilib-nonfree"] if nonfree_too else [])
            return repos.ensure_repo_steps(*pkgs)
        return steps

    cards = []

    def add(title, desc, packages, recommended, **kwargs):
        label = title + ("  ★ recommended" if recommended else "")
        cards.append(ui.PackageCard(win, label, desc, packages, **kwargs))

    gsec = ui.section(box, "Graphics drivers",
                      "Cards marked ★ match the hardware found. Mesa packages are shared by Intel, AMD "
                      "and nouveau.")
    grid = ui.flow()
    gsec.append(grid)
    add("Intel graphics", "Mesa OpenGL/Vulkan and VA-API video decoding for Intel GPUs.",
        ["mesa-dri", "vulkan-loader", "mesa-vulkan-intel", "intel-video-accel"], "Intel" in vendors)
    add("AMD graphics", "Mesa OpenGL/Vulkan (RADV) and VA-API video decoding for AMD GPUs.",
        ["mesa-dri", "vulkan-loader", "mesa-vulkan-radeon", "mesa-vaapi", "xf86-video-amdgpu"], "AMD" in vendors)
    add("NVIDIA — open source (nouveau)", "Works out of the box for older cards; slow on recent ones.",
        ["mesa-dri", "xf86-video-nouveau"], False)
    if glibc64:
        add("NVIDIA — proprietary (current)", "For GTX 900 series and newer. From the nonfree repository; "
            "built for each kernel with DKMS, so kernel headers are installed too.",
            ["nvidia"], "NVIDIA" in vendors, pre_install=nonfree)
        add("NVIDIA — proprietary 470 (Kepler)", "For GTX 600/700 series cards.", ["nvidia470"], False,
            pre_install=nonfree)
        add("NVIDIA — proprietary 390 (Fermi)", "For GTX 400/500 series cards. Old and unmaintained upstream.",
            ["nvidia390"], False, pre_install=nonfree)
    for card in cards:
        grid.append(card.widget)

    if glibc64:
        msec = ui.section(box, "32-bit graphics (Steam, Wine)",
                          "Needs the multilib repository, which is enabled automatically.")
        mgrid = ui.flow()
        msec.append(mgrid)
        extra = []
        extra.append(ui.PackageCard(win, "32-bit Mesa + Vulkan", "For Intel and AMD GPUs.",
                                    ["mesa-dri-32bit", "vulkan-loader-32bit"]
                                    + (["mesa-vulkan-intel-32bit"] if "Intel" in vendors else [])
                                    + (["mesa-vulkan-radeon-32bit"] if "AMD" in vendors or not vendors else []),
                                    pre_install=multilib()))
        extra.append(ui.PackageCard(win, "32-bit NVIDIA libraries", "For the proprietary nvidia driver.",
                                    ["nvidia-libs-32bit"], pre_install=multilib(True)))
        for card in extra:
            mgrid.append(card.widget)
        cards.extend(extra)

    fsec = ui.section(box, "Firmware and microcode",
                      "Microcode fixes CPU bugs; it is loaded early by dracut, so the initramfs is rebuilt "
                      "after installing it.")
    fgrid = ui.flow()
    fsec.append(fgrid)
    fw = [ui.PackageCard(win, "Full linux-firmware", "All firmware: Wi-Fi, Bluetooth, GPUs.", ["linux-firmware"],
                         allow_remove=False)]
    if cpu_vendor() == "Intel" or not cpu_vendor():
        fw.append(ui.PackageCard(win, "Intel CPU microcode", "intel-ucode from the nonfree repository.",
                                 ["intel-ucode"], pre_install=nonfree,
                                 post_install=rebuild or ["echo 'No kernel found to rebuild.'"]))
    if cpu_vendor() == "AMD" or not cpu_vendor():
        fw.append(ui.PackageCard(win, "AMD CPU microcode", "Included in linux-firmware-amd.",
                                 ["linux-firmware-amd"], allow_remove=False,
                                 post_install=rebuild or ["echo 'No kernel found to rebuild.'"]))
    for card in fw:
        fgrid.append(card.widget)
    cards.extend(fw)

    if not glibc64:
        box.append(ui.label("NVIDIA proprietary drivers and 32-bit libraries are only built for x86_64 glibc.",
                            css="vtt-dim", wrap=True))

    hint = ui.label("After installing or switching a graphics driver, reboot.", css="vtt-dim")
    hint.set_halign(Gtk.Align.START)
    box.append(hint)

    def refresh():
        fn.invalidate_pkg_cache()
        for card in cards:
            card.refresh()
    outer.vtt_refresh = refresh
    return outer

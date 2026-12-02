# Changelog

## 2026.12.02 — 1.0.0

### Installation
- `install.sh`: one-line install with curl or wget, or from a git clone; `--uninstall`, `--branch`, `--no-deps`, `--no-services`.
- README install section covers curl, wget, git, make and xbps-src.

### What Changed
- First release: ArchLinux Tweak Tool remade for Void Linux as a new GTK4/Python code base.
- 17 pages: Status, Appearance, Desktop, Display manager, Drivers, Kernels, Locale & time, Logging,
  Maintenance, Network, Packages, Performance, Repositories, Services, Shells, Software, Users & groups.
- Changes run in an in-app task window (confirm → live output → result) instead of a pop-up terminal.

### Technical Details
- xbps for packages, runit for services, dracut through `xbps-reconfigure`, socklog for logs.
- Display manager switches go through a one-shot `/etc/rc.local` action, so the running session is never killed.
- Mirror list taken from void-linux/xmirror (`mirrors.yaml`, enabled mirrors).
- Unit tests with a fake root (`VTT_ROOT`), plus a `bash -n` check of every generated script.

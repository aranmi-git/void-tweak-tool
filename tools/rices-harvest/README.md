# Rebuilding the rice list

The Rices page lists the five most-starred GitHub rices per desktop/window manager, updated within the
past year. These scripts rebuild that list (they need an authenticated `gh` CLI). Run them in this folder:

1. `search.py`: name and topic searches per desktop, giving `candidates.json`
2. `pool.py`: the most-starred repositories tagged dotfiles, rice, ricing, unixporn…, giving `pool.json`
3. `codesearch.py` + `meta.py`: code search for each desktop's own config files (Xfce panel, Plasma
   layout, dconf dumps…), then stars and dates, giving `code_repos.json` and `code_meta.json`
4. `verify.py`: fetches file listings (no file contents) and keeps repositories that really contain a config
   for the desktop. It skips Nix-only setups, software projects, distro build trees and Docker images.
5. Review the full-desktop candidates by hand (automatic matching cannot tell a rice from an OS image),
   write the picks into `usr/share/void-tweak-tool/rices_data.py`, and run `testplan.py` to see what
   installing each one would copy.

Update `SINCE` in the scripts to one year before the day you run them. `depmap.py` holds the
config-folder → Void package map; check new names against `void-packages/srcpkgs`.

# Void Linux Tweak Tool
PREFIX  ?= /usr
DESTDIR ?=
SHARE    = $(DESTDIR)$(PREFIX)/share

.PHONY: install uninstall test lint run

install:
	install -d $(SHARE)/void-tweak-tool/data
	install -m 644 usr/share/void-tweak-tool/*.py $(SHARE)/void-tweak-tool/
	chmod 755 $(SHARE)/void-tweak-tool/void-tweak-tool.py
	install -m 644 usr/share/void-tweak-tool/data/* $(SHARE)/void-tweak-tool/data/
	for d in usr/share/void-tweak-tool/wallpapers/*/; do \
		install -d $(SHARE)/void-tweak-tool/wallpapers/$$(basename $$d); \
		install -m 644 $$d* $(SHARE)/void-tweak-tool/wallpapers/$$(basename $$d)/; \
	done
	install -d $(SHARE)/backgrounds
	ln -sfn ../void-tweak-tool/wallpapers $(SHARE)/backgrounds/void-tweak-tool
	install -Dm 755 usr/bin/void-tweak-tool $(DESTDIR)$(PREFIX)/bin/void-tweak-tool
	ln -sf void-tweak-tool $(DESTDIR)$(PREFIX)/bin/vtt
	install -Dm 755 usr/libexec/void-tweak-tool/vtt-pkexec $(DESTDIR)$(PREFIX)/libexec/void-tweak-tool/vtt-pkexec
	install -Dm 644 usr/share/applications/void-tweak-tool.desktop $(SHARE)/applications/void-tweak-tool.desktop
	install -Dm 644 usr/share/polkit-1/actions/org.voidtweaktool.pkexec.policy \
		$(SHARE)/polkit-1/actions/org.voidtweaktool.pkexec.policy
	install -Dm 644 usr/share/icons/hicolor/scalable/apps/void-tweak-tool.svg \
		$(SHARE)/icons/hicolor/scalable/apps/void-tweak-tool.svg

uninstall:
	rm -rf $(SHARE)/void-tweak-tool $(DESTDIR)$(PREFIX)/libexec/void-tweak-tool
	rm -f $(SHARE)/backgrounds/void-tweak-tool
	rm -f $(DESTDIR)$(PREFIX)/bin/void-tweak-tool $(DESTDIR)$(PREFIX)/bin/vtt
	rm -f $(SHARE)/applications/void-tweak-tool.desktop
	rm -f $(SHARE)/polkit-1/actions/org.voidtweaktool.pkexec.policy
	rm -f $(SHARE)/icons/hicolor/scalable/apps/void-tweak-tool.svg

test:
	python3 tests/test_vtt.py

lint:
	ruff check .

# look around without root and without touching anything
run:
	python3 usr/share/void-tweak-tool/void-tweak-tool.py --debug

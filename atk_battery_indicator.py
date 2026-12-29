#!/usr/bin/python3
"""Mostra a bateria do ATK Mercury I na barra superior (AppIndicator)."""
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as AppIndicator
from gi.repository import GLib, Gtk

from atk_battery import BatteryError, get_level

UPDATE_SECONDS = 5 * 60
RETRY_SECONDS = 30  # sem leitura: fone desligado ou dongle fora
MAX_FAILURES = 10  # falhas seguidas até parar de tentar sozinho


class BatteryIndicator:
    def __init__(self):
        self.timer = None
        self.failures = 0
        self.status = Gtk.MenuItem(label="Lendo a bateria…", sensitive=False)
        self.refresh = Gtk.MenuItem(label="Atualizar agora")
        self.refresh.connect("activate", self.on_refresh)
        close = Gtk.MenuItem(label="Sair")
        close.connect("activate", lambda _: Gtk.main_quit())

        menu = Gtk.Menu()
        for item in (self.status, Gtk.SeparatorMenuItem(), self.refresh, close):
            menu.append(item)
        menu.show_all()

        self.indicator = AppIndicator.Indicator.new(
            "atk-mercury-battery",
            "audio-headset-symbolic",
            AppIndicator.IndicatorCategory.HARDWARE,
        )
        self.indicator.set_title("Bateria do ATK Mercury I")
        self.indicator.set_menu(menu)
        self.indicator.set_label("…", "100%")
        self.indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.update()

    def on_refresh(self, _):
        self.failures = 0
        self.update()

    def update(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.refresh.set_sensitive(False)
        # A leitura leva cerca de 1 segundo; a thread evita travar o menu.
        threading.Thread(target=self._read, daemon=True).start()
        return GLib.SOURCE_REMOVE

    def _read(self):
        try:
            level = get_level()
            GLib.idle_add(self._on_level, level)
        except BatteryError as error:
            GLib.idle_add(self._on_failure, str(error))

    def _on_level(self, level):
        self.failures = 0
        self._show(f"{level}%", f"ATK Mercury I: {level}%")
        self._schedule(UPDATE_SECONDS)
        return GLib.SOURCE_REMOVE

    def _on_failure(self, reason):
        self.failures += 1
        if self.failures < MAX_FAILURES:
            self._show("--", reason)
            self._schedule(RETRY_SECONDS)
        else:
            self._show("--", f"{reason} Parei de tentar; clique em Atualizar agora.")
        return GLib.SOURCE_REMOVE

    def _show(self, label, status):
        self.indicator.set_label(label, "100%")
        self.status.set_label(status)
        self.refresh.set_sensitive(True)

    def _schedule(self, seconds):
        self.timer = GLib.timeout_add_seconds(seconds, self._on_timer)

    def _on_timer(self):
        self.timer = None
        return self.update()


if __name__ == "__main__":
    BatteryIndicator()
    Gtk.main()

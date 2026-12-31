#!/usr/bin/python3
"""Entry point for the native GTK4 TDP Controller desktop application."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Ensure desktop apps launch cleanly using Ubuntu's system GTK4/Adwaita stack
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib  # noqa: E402

from tdp_controller import APP_ID, APP_NAME  # noqa: E402
from tdp_controller.ui.main_window import TdpMainWindow  # noqa: E402


class TdpControllerApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        GLib.set_application_name(APP_NAME)
        GLib.set_prgname(APP_ID)
        self._win: TdpMainWindow | None = None

    def do_activate(self) -> None:
        if self._win is None:
            self._win = TdpMainWindow(self)
        self._win.present()


def main() -> int:
    app = TdpControllerApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    # Avoid leaking Anaconda/venv library overrides if executed from a conda shell
    os.environ.pop("QT_PLUGIN_PATH", None)
    raise SystemExit(main())

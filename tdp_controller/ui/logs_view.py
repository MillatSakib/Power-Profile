"""BIOS & Log view: hardware bridge details, architecture callout, and write history."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tdp_controller.config import AppConfig
from tdp_controller.hardware import HardwareInfo
from tdp_controller.ui.widgets import make_label


class LogsView(Gtk.ScrolledWindow):
    def __init__(
        self,
        hw: HardwareInfo,
        get_config: Callable[[], AppConfig],
        on_export_json: Callable[[], None],
        on_import_json: Callable[[], None],
        on_clear_log: Callable[[], None],
        on_install_daemon: Callable[[], None],
    ) -> None:
        super().__init__()
        self.hw = hw
        self.get_config = get_config
        self.on_export_json = on_export_json
        self.on_import_json = on_import_json
        self.on_clear_log = on_clear_log
        self.on_install_daemon = on_install_daemon

        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_hexpand(True)
        self.set_vexpand(True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        root.add_css_class("main-content")
        self.set_child(root)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        tcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        tcol.set_hexpand(True)
        tcol.append(make_label("BIOS & MSR Bridge", ["view-title"]))
        tcol.append(
            make_label(
                "Hardware interface status, instant register write history, and profile backups.",
                ["view-subtitle"],
            )
        )
        header.append(tcol)

        imp_btn = Gtk.Button(label="Import JSON")
        imp_btn.add_css_class("btn-secondary")
        imp_btn.set_valign(Gtk.Align.END)
        imp_btn.connect("clicked", lambda _b: self.on_import_json())
        header.append(imp_btn)

        exp_btn = Gtk.Button(label="Export JSON")
        exp_btn.add_css_class("btn-secondary")
        exp_btn.set_valign(Gtk.Align.END)
        exp_btn.connect("clicked", lambda _b: self.on_export_json())
        header.append(exp_btn)

        clr_btn = Gtk.Button(label="Clear Log")
        clr_btn.add_css_class("btn-secondary")
        clr_btn.set_valign(Gtk.Align.END)
        clr_btn.connect("clicked", lambda _b: self.on_clear_log())
        header.append(clr_btn)
        root.append(header)

        # Architecture callout
        callout = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        callout.add_css_class("arch-callout")
        icon = Gtk.Image.new_from_icon_name("dialog-information-symbolic")
        icon.set_pixel_size(18)
        icon.set_valign(Gtk.Align.START)
        icon.set_margin_top(2)
        callout.append(icon)
        cbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        cbox.append(make_label("How instant switching works without rebooting BIOS:", ["arch-title"]))
        cbox.append(
            make_label(
                "Writing UEFI/BIOS NVRAM directly requires a reboot. TDP Controller updates the CPU's "
                "live power-limit register safely through the Linux kernel intel-rapl:0 powercap interface "
                "(matching MSR 0x610 without ever touching bit 63 Lock), giving the exact same instant "
                "effect in milliseconds. Installing tdp-controllerd automatically re-applies your saved "
                "profile on every boot and suspend/resume.",
                ["arch-body"],
                wrap=True,
            )
        )
        callout.append(cbox)
        root.append(callout)

        # Hardware info grid card
        hw_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        hw_card.add_css_class("panel-card")
        hwh = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hwt = make_label("Detected Hardware & Daemon", ["panel-title"])
        hwt.set_hexpand(True)
        hwh.append(hwt)
        self.install_btn = Gtk.Button(label="Install System Daemon")
        self.install_btn.add_css_class("btn-eco")
        self.install_btn.connect("clicked", lambda _b: self.on_install_daemon())
        hwh.append(self.install_btn)
        hw_card.append(hwh)

        info_grid = Gtk.Grid()
        info_grid.set_column_spacing(18)
        info_grid.set_row_spacing(10)
        info_grid.set_column_homogeneous(True)

        items = [
            ("Processor", hw.cpu_full_name),
            ("Motherboard", f"{hw.board_name}"),
            ("BIOS / Kernel", f"{hw.bios_version} · {hw.kernel.split('-')[0]}"),
            ("Stock Base TDP", f"{hw.stock_tdp_w} W ({hw.p_core_count}P + {hw.e_core_count}E)" if hw.e_core_count else f"{hw.stock_tdp_w} W ({hw.physical_cores}C)"),
            ("MSR 0x610 Device", "Present (/dev/cpu/0/msr)" if hw.msr_dev_exists else "Missing (load msr)"),
            ("thermald / PPD", f"thermald: {'on' if hw.thermald_active else 'off'} · PPD: {'on' if hw.ppd_active else 'off'}"),
        ]
        for idx, (k, v) in enumerate(items):
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            cell.append(make_label(k, ["impact-label"]))
            val = make_label(v, ["table-cell", "mono"], wrap=True)
            val.set_selectable(True)
            cell.append(val)
            info_grid.attach(cell, idx % 3, idx // 3, 1, 1)

        # Dynamic daemon + lock status labels
        self.lock_lbl = make_label("MSR Lock: Checked on write", ["panel-sub", "mono"])
        self.daemon_lbl = make_label("Daemon: Checking…", ["panel-sub", "mono"])
        srow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        srow.append(self.lock_lbl)
        srow.append(self.daemon_lbl)
        hw_card.append(info_grid)
        hw_card.append(srow)
        root.append(hw_card)

        # Write History Table Panel
        tbl_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        tbl_panel.add_css_class("table-card")
        tbl_panel.set_overflow(Gtk.Overflow.HIDDEN)

        # Table header
        thead = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        thead.add_css_class("table-header")
        cols = [
            ("TIME", 84),
            ("PROFILE", 145),
            ("PL1 / PL2", 110),
            ("TAU", 56),
            ("REGISTER PAYLOAD", 190),
            ("TRIGGER", 120),
            ("LATENCY", 80),
        ]
        for title, width in cols:
            lbl = make_label(title, ["table-th"])
            lbl.set_size_request(width, -1)
            if title == "REGISTER PAYLOAD":
                lbl.set_hexpand(True)
            if title == "LATENCY":
                lbl.set_xalign(1.0)
            thead.append(lbl)
        tbl_panel.append(thead)

        self.rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        tbl_panel.append(self.rows_box)
        root.append(tbl_panel)

    def refresh(self, daemon_online: bool, msr_locked: bool | None) -> None:
        if daemon_online:
            self.daemon_lbl.set_text("Daemon: tdp-controllerd active (~3 ms, boot restore ON)")
            self.install_btn.set_label("Daemon Active")
        else:
            self.daemon_lbl.set_text("Daemon: offline (uses pkexec prompt on apply)")
            self.install_btn.set_label("Install System Daemon")

        if msr_locked is False:
            self.lock_lbl.set_text("MSR 0x610 Bit 63: 0 (UNLOCKED)")
        elif msr_locked is True:
            self.lock_lbl.set_text("MSR 0x610 Bit 63: 1 (LOCKED by BIOS)")
        else:
            self.lock_lbl.set_text("MSR 0x610 Bit 63: Read on apply / daemon")

        child = self.rows_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.rows_box.remove(child)
            child = nxt

        logs = self.get_config().logs
        if not logs:
            empty = make_label("No hardware limit writes recorded yet.", ["panel-sub"], xalign=0.5)
            empty.set_margin_top(26)
            empty.set_margin_bottom(26)
            self.rows_box.append(empty)
            return

        for entry in logs:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("table-row")

            t_lbl = make_label(entry.time, ["table-cell-muted", "mono"])
            t_lbl.set_size_request(84, -1)
            row.append(t_lbl)

            p_lbl = make_label(entry.profile, ["table-cell"])
            p_lbl.set_size_request(145, -1)
            p_lbl.set_ellipsize(3)
            row.append(p_lbl)

            l_lbl = make_label(f"{entry.pl1}W / {entry.pl2}W", ["table-cell", "mono"])
            l_lbl.set_size_request(110, -1)
            row.append(l_lbl)

            tau_lbl = make_label(f"{entry.tau}s", ["table-cell-muted", "mono"])
            tau_lbl.set_size_request(56, -1)
            row.append(tau_lbl)

            h_lbl = make_label(entry.hex, ["table-cell-muted", "mono"])
            h_lbl.set_size_request(190, -1)
            h_lbl.set_hexpand(True)
            h_lbl.set_selectable(True)
            row.append(h_lbl)

            trig_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            trig_box.set_size_request(120, -1)
            t_lower = entry.trigger.lower()
            chip_cls = (
                "chip-emerald"
                if "eco" in t_lower
                else ("chip-amber" if ("auto" in t_lower or "outage" in t_lower) else "chip-slate")
            )
            if entry.status == "ERR":
                chip_cls = "chip-rose"
            elif entry.status == "WARN":
                chip_cls = "chip-amber"
            trig_box.append(make_label(entry.trigger, ["chip", chip_cls]))
            row.append(trig_box)

            lat_lbl = make_label(entry.latency, ["sync-value", "mono"], xalign=1.0)
            lat_lbl.set_size_request(80, -1)
            row.append(lat_lbl)

            self.rows_box.append(row)

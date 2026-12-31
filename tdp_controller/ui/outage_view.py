"""Outage Rules view: real UPower monitoring, hotkeys, instant triggers, boot restore."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tdp_controller.config import AppConfig, RESTORE_DELAY_MAX_S, RESTORE_DELAY_MIN_S
from tdp_controller.power_monitor import PowerSupplyStatus
from tdp_controller.ui.widgets import make_label, make_status_dot


class OutageView(Gtk.ScrolledWindow):
    def __init__(
        self,
        get_config: Callable[[], AppConfig],
        on_rules_changed: Callable[[], None],
        on_eco_cut: Callable[[], None],
        on_restore_ac: Callable[[], None],
        on_register_hotkey: Callable[[], None],
        on_install_daemon: Callable[[], None],
    ) -> None:
        super().__init__()
        self.get_config = get_config
        self.on_rules_changed = on_rules_changed
        self.on_eco_cut = on_eco_cut
        self.on_restore_ac = on_restore_ac
        self.on_register_hotkey = on_register_hotkey
        self.on_install_daemon = on_install_daemon
        self._syncing = False
        self._profile_ids: list[str] = []

        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_hexpand(True)
        self.set_vexpand(True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        root.add_css_class("main-content")
        self.set_child(root)

        # Header
        tcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        tcol.append(make_label("Power Outage Rules", ["view-title"]))
        tcol.append(
            make_label(
                "Cut CPU wattage instantly when grid power drops to maximize UPS battery runtime.",
                ["view-subtitle"],
            )
        )
        root.append(tcol)

        # Real UPS / AC detection status banner
        ups_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ups_box.add_css_class("daemon-banner")
        self.ups_dot = make_status_dot("status-muted")
        ups_box.append(self.ups_dot)
        self.ups_status_lbl = make_label("Checking UPower / battery sensors...", [], wrap=True)
        self.ups_status_lbl.set_hexpand(True)
        ups_box.append(self.ups_status_lbl)
        self.ups_chip = make_label("UPower", ["chip", "chip-sky"])
        ups_box.append(self.ups_chip)
        root.append(ups_box)

        # 2x2 Grid of rule cards
        grid = Gtk.Grid()
        grid.set_row_spacing(14)
        grid.set_column_spacing(14)
        grid.set_row_homogeneous(False)
        grid.set_column_homogeneous(True)

        # Card 1: AC Loss Auto-Switch
        c1 = self._card()
        h1, self.loss_switch = self._rule_header(
            "AC Power Loss Auto-Switch",
            "Detects USB UPS / battery discharge via UPower and switches immediately.",
        )
        self.loss_switch.connect("state-set", self._on_loss_toggle)
        c1.append(h1)
        c1.append(self._divider())
        r1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl1 = make_label("Target Profile", ["field-label"])
        lbl1.set_hexpand(True)
        self.loss_dropdown = Gtk.DropDown()
        self.loss_dropdown.add_css_class("tdp-dropdown")
        self.loss_dropdown.connect("notify::selected", self._on_loss_target_change)
        r1.append(lbl1)
        r1.append(self.loss_dropdown)
        c1.append(r1)
        grid.attach(c1, 0, 0, 1, 1)

        # Card 2: Auto-Restore on AC Return
        c2 = self._card()
        h2, self.restore_switch = self._rule_header(
            "Auto-Restore on AC Return",
            "Waits for stable voltage before lifting PL1 and PL2 limits back up.",
        )
        self.restore_switch.connect("state-set", self._on_restore_toggle)
        c2.append(h2)
        c2.append(self._divider())
        r2a = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl2 = make_label("Restore To", ["field-label"])
        lbl2.set_hexpand(True)
        self.restore_dropdown = Gtk.DropDown()
        self.restore_dropdown.add_css_class("tdp-dropdown")
        self.restore_dropdown.connect("notify::selected", self._on_restore_target_change)
        r2a.append(lbl2)
        r2a.append(self.restore_dropdown)
        c2.append(r2a)

        r2b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        dl = make_label("Stabilize Delay", ["field-label"])
        dl.set_hexpand(True)
        self.delay_val_lbl = make_label("10 s", ["chip", "chip-sky", "mono"])
        r2b.append(dl)
        r2b.append(self.delay_val_lbl)
        c2.append(r2b)

        self.delay_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, RESTORE_DELAY_MIN_S, RESTORE_DELAY_MAX_S, 1
        )
        self.delay_scale.set_draw_value(False)
        self.delay_scale.add_css_class("tdp-scale")
        self.delay_scale.add_css_class("scale-sky")
        self.delay_scale.connect("value-changed", self._on_delay_change)
        c2.append(self.delay_scale)
        grid.attach(c2, 1, 0, 1, 1)

        # Card 3: Global Shortcut & CLI
        c3 = self._card()
        h3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        ht3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        ht3.set_hexpand(True)
        ht3.append(make_label("Global Emergency Shortcut", ["panel-title"]))
        ht3.append(
            make_label(
                "Triggers Eco Cut system-wide in GNOME, even during fullscreen apps.",
                ["panel-sub"],
                wrap=True,
            )
        )
        h3.append(ht3)
        kbd = make_label("Ctrl + Alt + E", ["kbd-combo", "mono"])
        kbd.set_valign(Gtk.Align.START)
        h3.append(kbd)
        c3.append(h3)
        c3.append(self._divider())
        b3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        note3 = make_label(
            "In-app: Ctrl+1..4 switches your first four profiles. CLI: tdpctl eco",
            ["panel-sub"],
            wrap=True,
        )
        note3.set_hexpand(True)
        b3.append(note3)
        hk_btn = Gtk.Button(label="Register Hotkey")
        hk_btn.add_css_class("btn-secondary")
        hk_btn.set_valign(Gtk.Align.CENTER)
        hk_btn.connect("clicked", lambda _b: self.on_register_hotkey())
        b3.append(hk_btn)
        c3.append(b3)
        grid.attach(c3, 0, 1, 1, 1)

        # Card 4: Instant Outage Control
        c4 = self._card()
        ht4 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        ht4.append(make_label("Instant UPS / Outage Action", ["panel-title"]))
        ht4.append(
            make_label(
                "Immediately apply your real emergency hardware power limits or restore AC profile.",
                ["panel-sub"],
                wrap=True,
            )
        )
        c4.append(ht4)
        c4.append(self._divider())
        acts = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        eco_btn = Gtk.Button(label="Trigger Eco Cut Now")
        eco_btn.add_css_class("btn-eco")
        eco_btn.connect("clicked", lambda _b: self.on_eco_cut())
        rest_btn = Gtk.Button(label="Restore AC Profile")
        rest_btn.add_css_class("btn-secondary")
        rest_btn.connect("clicked", lambda _b: self.on_restore_ac())
        acts.append(eco_btn)
        acts.append(rest_btn)
        c4.append(acts)
        grid.attach(c4, 1, 1, 1, 1)

        root.append(grid)

        # Boot Persistence & Daemon panel
        daemon_card = self._card()
        dh = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        dt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        dt.set_hexpand(True)
        dt.append(make_label("Passwordless Switching & Boot Persistence", ["panel-title"]))
        dt.append(
            make_label(
                "Install the local tdp-controllerd systemd service so switching takes ~3 ms "
                "without password prompts and your last active profile automatically re-applies "
                "after every reboot or suspend/resume.",
                ["panel-sub"],
                wrap=True,
            )
        )
        dh.append(dt)
        self.daemon_chip = make_label("Checking…", ["chip", "chip-slate"])
        self.daemon_chip.set_valign(Gtk.Align.START)
        dh.append(self.daemon_chip)
        daemon_card.append(dh)
        daemon_card.append(self._divider())
        df = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.daemon_hint_lbl = make_label(
            "Also supports apcupsd/NUT hooks via: tdpctl eco  /  tdpctl restore",
            ["panel-sub", "mono"],
            wrap=True,
        )
        self.daemon_hint_lbl.set_hexpand(True)
        df.append(self.daemon_hint_lbl)
        self.install_daemon_btn = Gtk.Button(label="Install / Update Daemon")
        self.install_daemon_btn.add_css_class("btn-primary")
        self.install_daemon_btn.connect("clicked", lambda _b: self.on_install_daemon())
        df.append(self.install_daemon_btn)
        daemon_card.append(df)
        root.append(daemon_card)

    def _card(self) -> Gtk.Box:
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13)
        b.add_css_class("panel-card")
        b.set_hexpand(True)
        return b

    def _divider(self) -> Gtk.Box:
        d = Gtk.Box()
        d.add_css_class("soft-divider")
        return d

    def _rule_header(self, title: str, sub: str) -> tuple[Gtk.Box, Gtk.Switch]:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        t.set_hexpand(True)
        t.append(make_label(title, ["panel-title"]))
        t.append(make_label(sub, ["panel-sub"], wrap=True))
        row.append(t)
        sw = Gtk.Switch()
        sw.add_css_class("tdp-switch")
        sw.set_valign(Gtk.Align.START)
        row.append(sw)
        return row, sw

    def refresh(self, daemon_online: bool, ps: PowerSupplyStatus) -> None:
        cfg = self.get_config()
        self._syncing = True

        self._profile_ids = [p.id for p in cfg.profiles]
        labels = [f"{p.name} ({p.pl1}W / {p.pl2}W)" for p in cfg.profiles]
        self.loss_dropdown.set_model(Gtk.StringList.new(labels))
        self.restore_dropdown.set_model(Gtk.StringList.new(labels))

        loss_idx = (
            self._profile_ids.index(cfg.ac_loss_target_id)
            if cfg.ac_loss_target_id in self._profile_ids
            else 0
        )
        rest_idx = (
            self._profile_ids.index(cfg.ac_restore_target_id)
            if cfg.ac_restore_target_id in self._profile_ids
            else 0
        )
        self.loss_dropdown.set_selected(loss_idx)
        self.restore_dropdown.set_selected(rest_idx)
        self.loss_switch.set_active(cfg.ac_loss_auto)
        self.restore_switch.set_active(cfg.ac_restore_auto)
        self.delay_scale.set_value(cfg.restore_delay_sec)
        self.delay_val_lbl.set_text(f"{cfg.restore_delay_sec} s")
        self._syncing = False

        self.update_power_supply(ps)
        self.update_daemon_status(daemon_online)

    def update_power_supply(self, ps: PowerSupplyStatus) -> None:
        for cls in ("status-online", "status-warning", "status-muted"):
            self.ups_dot.remove_css_class(cls)
        if ps.has_battery_or_ups:
            pct_str = f" · {ps.percentage:.0f}%" if ps.percentage is not None else ""
            if ps.ac_online:
                self.ups_dot.add_css_class("status-online")
                self.ups_status_lbl.set_text(f"{ps.device_name} detected — AC Online{pct_str}")
                self.ups_chip.set_text("Auto Ready")
            else:
                self.ups_dot.add_css_class("status-warning")
                self.ups_status_lbl.set_text(f"{ps.device_name} discharging on battery{pct_str}")
                self.ups_chip.set_text("On UPS")
        else:
            self.ups_dot.add_css_class("status-muted")
            self.ups_status_lbl.set_text(
                "No USB HID UPS or battery detected on this desktop. "
                "Use Eco Cut, Ctrl+Alt+E, or 'tdpctl eco' when grid power drops."
            )
            self.ups_chip.set_text("Manual / Hotkey")

    def update_daemon_status(self, online: bool) -> None:
        for cls in ("chip-emerald", "chip-amber", "chip-slate"):
            self.daemon_chip.remove_css_class(cls)
        if online:
            self.daemon_chip.add_css_class("chip-emerald")
            self.daemon_chip.set_text("Active · ~3 ms")
            self.install_daemon_btn.set_label("Reinstall / Update")
        else:
            self.daemon_chip.add_css_class("chip-amber")
            self.daemon_chip.set_text("Not Installed")
            self.install_daemon_btn.set_label("Install Daemon")

    def _on_loss_toggle(self, _sw: Gtk.Switch, state: bool) -> bool:
        if not self._syncing:
            self.get_config().ac_loss_auto = state
            self.on_rules_changed()
        return False

    def _on_restore_toggle(self, _sw: Gtk.Switch, state: bool) -> bool:
        if not self._syncing:
            self.get_config().ac_restore_auto = state
            self.on_rules_changed()
        return False

    def _on_loss_target_change(self, dd: Gtk.DropDown, _pspec: object) -> None:
        if self._syncing:
            return
        idx = dd.get_selected()
        if 0 <= idx < len(self._profile_ids):
            self.get_config().ac_loss_target_id = self._profile_ids[idx]
            self.on_rules_changed()

    def _on_restore_target_change(self, dd: Gtk.DropDown, _pspec: object) -> None:
        if self._syncing:
            return
        idx = dd.get_selected()
        if 0 <= idx < len(self._profile_ids):
            self.get_config().ac_restore_target_id = self._profile_ids[idx]
            self.on_rules_changed()

    def _on_delay_change(self, scale: Gtk.Scale) -> None:
        val = int(round(scale.get_value()))
        self.delay_val_lbl.set_text(f"{val} s")
        if not self._syncing:
            self.get_config().restore_delay_sec = val
            self.on_rules_changed()

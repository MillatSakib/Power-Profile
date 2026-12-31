"""Main native GTK4 + Libadwaita window for TDP Controller."""

from __future__ import annotations

import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from tdp_controller import APP_NAME
from tdp_controller.backend import ApplyResult, PowerBackend
from tdp_controller.config import AppConfig, LogEntry, PowerProfile
from tdp_controller.hardware import TelemetryReader, discover_hardware, encode_msr_0x610
from tdp_controller.installer import install_gnome_shortcut, run_daemon_installer
from tdp_controller.power_monitor import PowerMonitor, PowerSupplyStatus
from tdp_controller.ui.logs_view import LogsView
from tdp_controller.ui.outage_view import OutageView
from tdp_controller.ui.overview_view import OverviewView
from tdp_controller.ui.profiles_view import ProfilesView
from tdp_controller.ui.theme import DARK_CSS, LIGHT_CSS
from tdp_controller.ui.widgets import make_dot, make_label, make_logo_picture, make_status_dot

HISTORY_LEN = 60


class TdpMainWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(1280, 820)
        self.set_size_request(960, 620)
        self.add_css_class("app-root")

        # Hardware, config & backend
        self.hw = discover_hardware()
        self.cfg = AppConfig.load(stock_tdp_w=self.hw.stock_tdp_w)
        self.reader = TelemetryReader(self.hw)
        self.backend = PowerBackend()
        self._daemon_online = self.backend.is_daemon_online()
        self._msr_locked: bool | None = self.hw.msr_locked

        # Sync active profile with current hardware limits on startup if matching
        pl1_now, pl2_now, _ = self.reader.read_rapl_limits()
        matched = self.cfg.match_profile_by_limits(
            int(round(pl1_now)) if pl1_now is not None else None,
            int(round(pl2_now)) if pl2_now is not None else None,
        )
        if matched is not None:
            self.cfg.active_profile_id = matched.id
            self.cfg.selected_profile_id = matched.id

        # Power monitor & state
        self.power_monitor = PowerMonitor(on_transition=self._on_real_ac_transition)
        self._ps = self.power_monitor.last_status
        self._on_ups_mode = self._ps.has_battery_or_ups and not self._ps.ac_online
        self._restore_timer_id: int | None = None
        self._last_sync_ts = time.monotonic()
        self._last_sync_latency_str = "Live"
        self._applying = False
        self._poll_ms: int | None = self.cfg.poll_interval_ms
        self._poll_timer_id: int | None = None
        self._sync_timer_id: int | None = None
        self._toast_timer_id: int | None = None

        self._power_hist: deque[float] = deque(maxlen=HISTORY_LEN)
        self._freq_hist: deque[float] = deque(maxlen=HISTORY_LEN)

        # Theme CSS Provider
        self._css_provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, self._css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        # Outer overlay for crisp toast notifications
        self._overlay = Gtk.Overlay()
        self.set_content(self._overlay)

        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._overlay.set_child(shell)

        # Toast notification
        self._toast_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._toast_box.add_css_class("toast-box")
        self._toast_box.set_halign(Gtk.Align.END)
        self._toast_box.set_valign(Gtk.Align.END)
        self._toast_box.set_margin_end(22)
        self._toast_box.set_margin_bottom(20)
        self._toast_box.set_visible(False)
        self._toast_dot = make_status_dot("status-online")
        self._toast_lbl = make_label("", [])
        self._toast_box.append(self._toast_dot)
        self._toast_box.append(self._toast_lbl)
        self._overlay.add_overlay(self._toast_box)

        # Headerbar
        shell.append(self._build_headerbar())

        # Workspace: Sidebar + Content Area
        workspace = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        workspace.set_vexpand(True)
        workspace.append(self._build_sidebar())

        content_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        content_col.set_hexpand(True)
        content_col.set_vexpand(True)

        # Outage Banner (visible in UPS / Eco Cut state)
        self._outage_banner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._outage_banner.add_css_class("outage-banner")
        self._outage_banner.set_margin_start(24)
        self._outage_banner.set_margin_end(24)
        self._outage_banner.set_margin_top(16)
        self._outage_banner.set_visible(False)
        warn_ic = Gtk.Image.new_from_icon_name("dialog-warning-symbolic")
        warn_ic.set_pixel_size(16)
        self._outage_banner.append(warn_ic)
        self._outage_lbl = make_label(
            "UPS / Emergency Eco active — CPU wattage capped for extended battery backup.",
            [],
        )
        self._outage_lbl.set_hexpand(True)
        self._outage_banner.append(self._outage_lbl)
        rest_btn = Gtk.Button(label="Restore AC")
        rest_btn.add_css_class("banner-action")
        rest_btn.connect("clicked", lambda _b: self._restore_ac_profile())
        self._outage_banner.append(rest_btn)
        content_col.append(self._outage_banner)

        # Stacked 4 Views
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(140)
        self.stack.set_hexpand(True)
        self.stack.set_vexpand(True)

        self.overview_view = OverviewView(
            hw=self.hw,
            on_apply_profile=self.apply_profile_by_id,
            on_goto_profiles=lambda: self.switch_view("profiles"),
            on_poll_change=self._set_poll_interval,
        )
        self.profiles_view = ProfilesView(
            hw=self.hw,
            get_config=lambda: self.cfg,
            on_save_profile=self._save_profile,
            on_new_profile=self._new_profile,
            on_duplicate_profile=self._duplicate_profile,
            on_delete_profile=self._delete_profile,
        )
        self.outage_view = OutageView(
            get_config=lambda: self.cfg,
            on_rules_changed=self._on_rules_changed,
            on_eco_cut=self.trigger_eco_cut,
            on_restore_ac=self._restore_ac_profile,
            on_register_hotkey=self._register_hotkey,
            on_install_daemon=self._install_daemon,
        )
        self.logs_view = LogsView(
            hw=self.hw,
            get_config=lambda: self.cfg,
            on_export_json=self._export_json,
            on_import_json=self._import_json,
            on_clear_log=self._clear_log,
            on_install_daemon=self._install_daemon,
        )

        self.stack.add_named(self.overview_view, "overview")
        self.stack.add_named(self.profiles_view, "profiles")
        self.stack.add_named(self.outage_view, "outage")
        self.stack.add_named(self.logs_view, "logs")
        content_col.append(self.stack)

        workspace.append(content_col)
        shell.append(workspace)

        # Keyboard shortcuts (Ctrl+1..4, Ctrl+Alt+E)
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        # Apply theme and populate initial UI
        self._apply_theme(self.cfg.theme)
        self.overview_view.sync_poll_selection(self._poll_ms)
        self._refresh_all_lists()
        self._update_ac_pill()
        self._sample_once()
        GLib.timeout_add(220, self._warmup_second_sample)
        self._restart_poll_timer()
        self._sync_timer_id = GLib.timeout_add_seconds(1, self._tick_secondary)
        self.connect("close-request", self._on_close)

    def _build_headerbar(self) -> Adw.HeaderBar:
        hb = Adw.HeaderBar()
        hb.add_css_class("tdp-header")
        hb.set_show_title(False)

        # Left brand & hardware status badge
        left = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        left.set_margin_start(4)
        left.set_valign(Gtk.Align.CENTER)

        logo_wrap = Gtk.Box()
        logo_wrap.add_css_class("brand-mark-box")
        logo_wrap.set_valign(Gtk.Align.CENTER)
        logo_wrap.append(make_logo_picture(28))
        left.append(logo_wrap)

        left.append(make_label("TDP Controller", ["brand-name"]))
        left.append(make_label("Power Manager", ["brand-sub"]))

        sep = Gtk.Box()
        sep.add_css_class("header-sep")
        left.append(sep)

        hw_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self._hw_dot = make_status_dot("status-online" if self.hw.rapl_available else "status-warning")
        hw_row.append(self._hw_dot)
        badge_tail = "MSR 0x610 Ready" if self.hw.rapl_available else "RAPL Missing"
        hw_row.append(make_label(f"{self.hw.cpu_short_name} · {badge_tail}", ["hw-badge"]))
        left.append(hw_row)
        hb.pack_start(left)

        # Right controls: AC pill, Eco Cut, Theme toggle
        right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        right.set_margin_end(4)
        right.set_valign(Gtk.Align.CENTER)

        self._ac_btn = Gtk.Button()
        self._ac_btn.add_css_class("pill-toggle")
        ac_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self._ac_dot = make_status_dot("status-online")
        self._ac_lbl = make_label("AC Online", [])
        ac_inner.append(self._ac_dot)
        ac_inner.append(self._ac_lbl)
        self._ac_btn.set_child(ac_inner)
        self._ac_btn.set_tooltip_text("Toggle UPS / AC mode (switches power profile)")
        self._ac_btn.connect("clicked", self._on_ac_pill_clicked)
        right.append(self._ac_btn)

        eco_btn = Gtk.Button()
        eco_btn.add_css_class("btn-eco")
        eco_in = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        eco_ic = Gtk.Image.new_from_icon_name("system-shutdown-symbolic")
        eco_ic.set_pixel_size(14)
        eco_in.append(eco_ic)
        eco_in.append(make_label("Eco Cut", []))
        eco_btn.set_child(eco_in)
        eco_btn.set_tooltip_text("Instant emergency UPS power cap (Ctrl+Alt+E)")
        eco_btn.connect("clicked", lambda _b: self.trigger_eco_cut())
        right.append(eco_btn)

        self._theme_btn = Gtk.Button(icon_name="weather-clear-night-symbolic")
        self._theme_btn.add_css_class("header-icon-btn")
        self._theme_btn.set_tooltip_text("Toggle Dark / Light theme")
        self._theme_btn.connect("clicked", lambda _b: self._toggle_theme())
        right.append(self._theme_btn)

        hb.pack_end(right)
        return hb

    def _build_sidebar(self) -> Gtk.Box:
        sb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        sb.add_css_class("sidebar")
        sb.set_size_request(224, -1)
        sb.set_vexpand(True)

        nav = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._nav_buttons: dict[str, Gtk.Button] = {}
        nav_items = [
            ("overview", "view-grid-symbolic", "Overview", False),
            ("profiles", "preferences-other-symbolic", "Profiles", True),
            ("outage", "security-high-symbolic", "Outage Rules", False),
            ("logs", "utilities-terminal-symbolic", "BIOS & Log", False),
        ]
        for view_id, icon_name, label_txt, show_count in nav_items:
            btn = Gtk.Button()
            btn.add_css_class("nav-item")
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            ic = Gtk.Image.new_from_icon_name(icon_name)
            ic.set_pixel_size(16)
            row.append(ic)
            lbl = make_label(label_txt, [])
            lbl.set_hexpand(True)
            row.append(lbl)
            if show_count:
                self._profile_count_lbl = make_label(str(len(self.cfg.profiles)), ["nav-count", "mono"])
                row.append(self._profile_count_lbl)
            btn.set_child(row)
            btn.connect("clicked", lambda _b, vid=view_id: self.switch_view(vid))
            self._nav_buttons[view_id] = btn
            nav.append(btn)
        sb.append(nav)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sb.append(spacer)

        # Sidebar footer: Active Profile Summary card + Last Sync strip
        footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.add_css_class("active-summary-card")
        card.append(make_label("ACTIVE PROFILE", ["summary-eyebrow"]))
        prow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._sb_dot = make_dot("dot-sky")
        self._sb_name = make_label("Balanced", ["summary-name"])
        self._sb_name.set_ellipsize(3)
        prow.append(self._sb_dot)
        prow.append(self._sb_name)
        card.append(prow)
        self._sb_limits = make_label("PL1 65W · PL2 110W", ["summary-limits", "mono"])
        card.append(self._sb_limits)
        footer.append(card)

        sync_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sync_row.set_margin_start(4)
        sync_row.set_margin_end(4)
        sl = make_label("Last sync", ["sync-label"])
        sl.set_hexpand(True)
        self._sb_sync_lbl = make_label("Live", ["sync-value", "mono"], xalign=1.0)
        sync_row.append(sl)
        sync_row.append(self._sb_sync_lbl)
        footer.append(sync_row)
        sb.append(footer)

        self._set_nav_active("overview")
        return sb

    def _set_nav_active(self, view_id: str) -> None:
        for vid, btn in self._nav_buttons.items():
            if vid == view_id:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

    def switch_view(self, view_id: str) -> None:
        self.stack.set_visible_child_name(view_id)
        self._set_nav_active(view_id)
        if view_id == "profiles":
            self.profiles_view.refresh()
        elif view_id == "outage":
            self._daemon_online = self.backend.is_daemon_online()
            self.outage_view.refresh(self._daemon_online, self._ps)
        elif view_id == "logs":
            self._daemon_online = self.backend.is_daemon_online()
            self.logs_view.refresh(self._daemon_online, self._msr_locked)

    def _apply_theme(self, theme: str) -> None:
        self.cfg.theme = "light" if theme == "light" else "dark"
        css = LIGHT_CSS if self.cfg.theme == "light" else DARK_CSS
        self._css_provider.load_from_data(css.encode("utf-8"))
        mgr = Adw.StyleManager.get_default()
        mgr.set_color_scheme(
            Adw.ColorScheme.FORCE_LIGHT if self.cfg.theme == "light" else Adw.ColorScheme.FORCE_DARK
        )
        self._theme_btn.set_icon_name(
            "weather-clear-symbolic" if self.cfg.theme == "dark" else "weather-clear-night-symbolic"
        )
        self.overview_view.set_theme(self.cfg.theme)

    def _toggle_theme(self) -> None:
        nxt = "light" if self.cfg.theme == "dark" else "dark"
        self._apply_theme(nxt)
        self.cfg.save()
        self._sample_once()

    def _update_sidebar_summary(self) -> None:
        active = self.cfg.get_active()
        self._sb_name.set_text(active.name)
        self._sb_limits.set_text(f"PL1 {active.pl1}W · PL2 {active.pl2}W")
        for c in ("emerald", "amber", "sky", "rose", "slate"):
            self._sb_dot.remove_css_class(f"dot-{c}")
        self._sb_dot.add_css_class(f"dot-{active.color}")
        self._profile_count_lbl.set_text(str(len(self.cfg.profiles)))

    def _refresh_all_lists(self) -> None:
        self._update_sidebar_summary()
        self.overview_view.rebuild_quick_profiles(self.cfg)
        self.profiles_view.refresh()
        self.outage_view.refresh(self._daemon_online, self._ps)
        self.logs_view.refresh(self._daemon_online, self._msr_locked)

    def _update_ac_pill(self) -> None:
        for cls in ("status-online", "status-warning"):
            self._ac_dot.remove_css_class(cls)
            self._hw_dot.remove_css_class(cls)
        if self._on_ups_mode:
            self._ac_btn.add_css_class("is-battery")
            self._ac_dot.add_css_class("status-warning")
            self._hw_dot.add_css_class("status-warning")
            self._ac_lbl.set_text("On UPS / Eco")
            self._outage_banner.set_visible(True)
        else:
            self._ac_btn.remove_css_class("is-battery")
            self._ac_dot.add_css_class("status-online")
            self._hw_dot.add_css_class("status-online")
            self._ac_lbl.set_text("AC Online")
            self._outage_banner.set_visible(False)

    def _show_toast(self, message: str, kind: str = "ok") -> None:
        for cls in ("status-online", "status-warning", "status-danger"):
            self._toast_dot.remove_css_class(cls)
        dot_cls = "status-online" if kind == "ok" else ("status-warning" if kind == "warn" else "status-danger")
        self._toast_dot.add_css_class(dot_cls)
        self._toast_lbl.set_text(message)
        self._toast_box.set_visible(True)
        if self._toast_timer_id is not None:
            GLib.source_remove(self._toast_timer_id)
        self._toast_timer_id = GLib.timeout_add(3000, self._hide_toast)

    def _hide_toast(self) -> bool:
        self._toast_box.set_visible(False)
        self._toast_timer_id = None
        return False

    def _set_poll_interval(self, ms: int | None) -> None:
        self._poll_ms = ms
        if ms is not None:
            self.cfg.poll_interval_ms = ms
            self.cfg.save()
        self._restart_poll_timer()

    def _restart_poll_timer(self) -> None:
        if self._poll_timer_id is not None:
            GLib.source_remove(self._poll_timer_id)
            self._poll_timer_id = None
        if self._poll_ms is not None:
            self._poll_timer_id = GLib.timeout_add(self._poll_ms, self._on_poll_tick)

    def _warmup_second_sample(self) -> bool:
        # Second sample ~220ms after startup so energy_uj delta gives real wattage right away!
        self._sample_once()
        return False

    def _on_poll_tick(self) -> bool:
        self._sample_once()
        return True

    def _sample_once(self) -> None:
        sample = self.reader.sample()
        if self.hw.msr_locked is not None:
            self._msr_locked = self.hw.msr_locked
        if sample.tdp_w is not None:
            self._power_hist.append(sample.tdp_w)
        elif self._power_hist:
            self._power_hist.append(self._power_hist[-1])
        self._freq_hist.append(sample.avg_freq_ghz)

        self.overview_view.update_telemetry(
            sample=sample,
            power_hist=list(self._power_hist),
            freq_hist=list(self._freq_hist),
            active_profile=self.cfg.get_active(),
            daemon_online=self._daemon_online,
        )

    def _tick_secondary(self) -> bool:
        age = int(time.monotonic() - self._last_sync_ts)
        if age < 2 and self._last_sync_latency_str != "Live":
            self._sb_sync_lbl.set_text(self._last_sync_latency_str)
        elif self._last_sync_latency_str == "Live":
            self._sb_sync_lbl.set_text("Live" if self._daemon_online else "Read-only")
        else:
            self._sb_sync_lbl.set_text(f"{age}s ago")

        ps = self.power_monitor.poll()
        self._ps = ps
        self.outage_view.update_power_supply(ps)
        return True

    def _on_real_ac_transition(self, ac_online: bool, ps: PowerSupplyStatus) -> None:
        GLib.idle_add(self._handle_ac_transition_ui, ac_online, ps)

    def _handle_ac_transition_ui(self, ac_online: bool, ps: PowerSupplyStatus) -> bool:
        if self._restore_timer_id is not None:
            GLib.source_remove(self._restore_timer_id)
            self._restore_timer_id = None
        if not ac_online and self.cfg.ac_loss_auto:
            self._on_ups_mode = True
            self._update_ac_pill()
            outage = self.cfg.get_outage_profile()
            self.apply_profile_by_id(outage.id, "AC Loss Auto")
        elif ac_online and self.cfg.ac_restore_auto:
            delay_s = self.cfg.restore_delay_sec
            self._show_toast(f"AC returned — restoring profile in {delay_s}s…", "warn")
            self._restore_timer_id = GLib.timeout_add_seconds(delay_s, self._delayed_restore)
        return False

    def _delayed_restore(self) -> bool:
        self._restore_timer_id = None
        self._restore_ac_profile(trigger="AC Return Auto")
        return False

    def _on_ac_pill_clicked(self, _btn: Gtk.Button) -> None:
        if self._on_ups_mode:
            self._restore_ac_profile(trigger="AC Return")
        else:
            self.trigger_eco_cut(trigger="UPS Mode")

    def trigger_eco_cut(self, trigger: str = "Eco Cut") -> None:
        self._on_ups_mode = True
        self._update_ac_pill()
        eco = self.cfg.get_outage_profile()
        self.apply_profile_by_id(eco.id, trigger)

    def _restore_ac_profile(self, trigger: str = "AC Restore") -> None:
        self._on_ups_mode = False
        self._update_ac_pill()
        target = self.cfg.get_restore_profile()
        self.apply_profile_by_id(target.id, trigger)

    def apply_profile_by_id(self, profile_id: str, trigger: str = "Manual") -> None:
        prof = self.cfg.get_profile(profile_id)
        if prof is None or self._applying:
            return
        self._applying = True
        self._sb_sync_lbl.set_text("Applying…")

        def worker() -> None:
            res = self.backend.apply_profile(prof, allow_pkexec=True)
            GLib.idle_add(self._on_apply_done, prof, trigger, res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_apply_done(self, prof: PowerProfile, trigger: str, res: ApplyResult) -> bool:
        self._applying = False
        lat_str = f"{res.latency_ms:.0f} ms" if res.latency_ms >= 10 else f"{res.latency_ms:.1f} ms"
        if res.msr_locked is not None:
            self._msr_locked = res.msr_locked
        self._daemon_online = res.mode == "daemon" or self.backend.is_daemon_online()

        if res.ok:
            self.cfg.active_profile_id = prof.id
            actual_pl1 = int(round(res.actual_pl1_w if res.actual_pl1_w is not None else prof.pl1))
            actual_pl2 = int(round(res.actual_pl2_w if res.actual_pl2_w is not None else prof.pl2))
            actual_tau = int(round(res.actual_tau_s if res.actual_tau_s is not None else prof.tau))
            reg_hex = res.msr_hex or encode_msr_0x610(actual_pl1, actual_pl2, actual_tau, clamp=prof.clamp)

            self.cfg.add_log(
                LogEntry(
                    time=time.strftime("%H:%M:%S"),
                    profile=prof.name,
                    pl1=actual_pl1,
                    pl2=actual_pl2,
                    tau=actual_tau,
                    hex=reg_hex,
                    trigger=trigger,
                    latency=lat_str,
                    status="WARN" if res.warnings else "OK",
                )
            )
            self.cfg.save()
            self._last_sync_ts = time.monotonic()
            self._last_sync_latency_str = lat_str
            self.overview_view.set_last_latency(lat_str)
            self._sb_sync_lbl.set_text(lat_str)
            self._refresh_all_lists()
            self._sample_once()

            msg = f"Applied {prof.name} · PL1 {actual_pl1}W / PL2 {actual_pl2}W ({lat_str})"
            if res.warnings:
                msg += f" · {res.warnings[0]}"
                self._show_toast(msg, "warn")
            else:
                self._show_toast(msg, "ok")
        else:
            err = res.error or "Failed to write power limits."
            self.cfg.add_log(
                LogEntry(
                    time=time.strftime("%H:%M:%S"),
                    profile=prof.name,
                    pl1=prof.pl1,
                    pl2=prof.pl2,
                    tau=prof.tau,
                    hex="—",
                    trigger=trigger,
                    latency=lat_str,
                    status="ERR",
                )
            )
            self.cfg.save()
            self._sb_sync_lbl.set_text("Error")
            self.logs_view.refresh(self._daemon_online, self._msr_locked)
            self._show_toast(err, "err")
        return False

    def _save_profile(self, updated: PowerProfile, and_apply: bool) -> None:
        if updated.outage_default:
            for p in self.cfg.profiles:
                p.outage_default = False
            self.cfg.ac_loss_target_id = updated.id

        for idx, p in enumerate(self.cfg.profiles):
            if p.id == updated.id:
                self.cfg.profiles[idx] = updated
                break
        self.cfg.selected_profile_id = updated.id
        self.cfg.ensure_integrity(stock_tdp_w=self.hw.stock_tdp_w)
        self.cfg.save()
        self._refresh_all_lists()

        if and_apply:
            self.apply_profile_by_id(updated.id, "Editor Apply")
        else:
            self._show_toast(f"Saved {updated.name}", "ok")

    def _new_profile(self) -> None:
        pid = f"custom_{int(time.time())}"
        prof = PowerProfile(
            id=pid,
            name=f"Custom {len(self.cfg.profiles) + 1}",
            desc="Custom PL1 and PL2 power limit preset.",
            pl1=45,
            pl2=75,
            tau=20,
            clamp=True,
            disable_turbo=False,
            max_perf_pct=100,
            epp="balance_power",
            color="sky",
            outage_default=False,
        )
        self.cfg.profiles.append(prof)
        self.cfg.selected_profile_id = pid
        self.cfg.save()
        self._refresh_all_lists()
        self.profiles_view.focus_name()

    def _duplicate_profile(self, profile_id: str) -> None:
        src = self.cfg.get_profile(profile_id)
        if src is None:
            return
        copy_id = f"copy_{int(time.time())}"
        copy_prof = PowerProfile(
            id=copy_id,
            name=f"{src.name} Copy"[:28],
            desc=src.desc,
            pl1=src.pl1,
            pl2=src.pl2,
            tau=src.tau,
            clamp=src.clamp,
            disable_turbo=src.disable_turbo,
            max_perf_pct=src.max_perf_pct,
            epp=src.epp,
            color=src.color,
            outage_default=False,
        )
        self.cfg.profiles.append(copy_prof)
        self.cfg.selected_profile_id = copy_id
        self.cfg.save()
        self._refresh_all_lists()
        self._show_toast(f"Duplicated {src.name}", "ok")

    def _delete_profile(self, profile_id: str) -> None:
        if len(self.cfg.profiles) <= 1:
            self._show_toast("At least one profile must remain.", "warn")
            return
        target = self.cfg.get_profile(profile_id)
        self.cfg.profiles = [p for p in self.cfg.profiles if p.id != profile_id]
        self.cfg.ensure_integrity(stock_tdp_w=self.hw.stock_tdp_w)
        self.cfg.save()
        self._refresh_all_lists()
        self._show_toast(f'Deleted "{target.name if target else "profile"}".', "ok")

    def _on_rules_changed(self) -> None:
        self.cfg.save()

    def _register_hotkey(self) -> None:
        ok, msg = install_gnome_shortcut("<Control><Alt>e")
        self._show_toast(msg, "ok" if ok else "err")

    def _install_daemon(self) -> None:
        self._show_toast("Opening authentication prompt to install tdp-controllerd…", "warn")

        def worker() -> None:
            ok, msg = run_daemon_installer()
            GLib.idle_add(self._on_daemon_install_done, ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_daemon_install_done(self, ok: bool, msg: str) -> bool:
        self._daemon_online = self.backend.is_daemon_online()
        if self._daemon_online:
            st = self.backend.daemon_status()
            if st and st.get("msr_locked") is not None:
                self._msr_locked = bool(st["msr_locked"])
        self.outage_view.update_daemon_status(self._daemon_online)
        self.logs_view.refresh(self._daemon_online, self._msr_locked)
        self._show_toast(msg, "ok" if ok else "err")
        return False

    def _clear_log(self) -> None:
        self.cfg.logs.clear()
        self.cfg.save()
        self.logs_view.refresh(self._daemon_online, self._msr_locked)
        self._show_toast("Cleared register write log.", "ok")

    def _export_json(self) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_initial_name("tdp-controller-profiles.json")
        dialog.save(self, None, self._on_export_finish)

    def _on_export_finish(self, dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.save_finish(result)
            if gfile is None:
                return
            path = gfile.get_path()
            if path:
                Path(path).write_text(self.cfg.export_profiles_json(), encoding="utf-8")
                self._show_toast(f"Exported profiles to {Path(path).name}", "ok")
        except GLib.Error:
            pass
        except OSError as exc:
            self._show_toast(f"Export failed: {exc}", "err")

    def _import_json(self) -> None:
        dialog = Gtk.FileDialog()
        dialog.open(self, None, self._on_import_finish)

    def _on_import_finish(self, dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.open_finish(result)
            if gfile is None:
                return
            path = gfile.get_path()
            if path:
                raw = Path(path).read_text(encoding="utf-8")
                count = self.cfg.import_profiles_json(raw)
                self.cfg.save()
                self._refresh_all_lists()
                self._show_toast(f"Imported {count} profiles from {Path(path).name}", "ok")
        except GLib.Error:
            pass
        except Exception as exc:
            self._show_toast(f"Import failed: {exc}", "err")

    def _on_key_pressed(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        state: Gdk.ModifierType,
    ) -> bool:
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)

        if ctrl and alt and keyval in (Gdk.KEY_e, Gdk.KEY_E):
            self.trigger_eco_cut("Hotkey Eco")
            return True
        if ctrl and not alt and not shift:
            idx_map = {
                Gdk.KEY_1: 0,
                Gdk.KEY_2: 1,
                Gdk.KEY_3: 2,
                Gdk.KEY_4: 3,
            }
            if keyval in idx_map:
                idx = idx_map[keyval]
                if idx < len(self.cfg.profiles):
                    self.apply_profile_by_id(self.cfg.profiles[idx].id, f"Hotkey ^{idx + 1}")
                    return True
        return False

    def _on_close(self, _win: Gtk.Window) -> bool:
        for tid in (self._poll_timer_id, self._sync_timer_id, self._restore_timer_id, self._toast_timer_id):
            if tid is not None:
                GLib.source_remove(tid)
        self.cfg.save()
        return False

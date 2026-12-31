"""Overview view: KPI cards, quick profile switcher, live chart, and core clocks."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tdp_controller.config import AppConfig, COLOR_HEX, COLOR_HEX_LIGHT, PowerProfile
from tdp_controller.hardware import HardwareInfo, TelemetrySample
from tdp_controller.ui.widgets import DualAxisTelemetryChart, SlimMeterBar, make_dot, make_label


class OverviewView(Gtk.ScrolledWindow):
    def __init__(
        self,
        hw: HardwareInfo,
        on_apply_profile: Callable[[str, str], None],
        on_goto_profiles: Callable[[], None],
        on_poll_change: Callable[[int | None], None],
    ) -> None:
        super().__init__()
        self.hw = hw
        self.on_apply_profile = on_apply_profile
        self.on_goto_profiles = on_goto_profiles
        self.on_poll_change = on_poll_change
        self._theme = "dark"
        self._core_rows: dict[str, tuple[SlimMeterBar, Gtk.Label]] = {}
        self._poll_buttons: dict[int | None, Gtk.Button] = {}

        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_hexpand(True)
        self.set_vexpand(True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.add_css_class("main-content")
        self.set_child(root)

        # Header row
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        title_col.set_hexpand(True)
        title_col.append(make_label("Live Power Telemetry", ["view-title"]))
        title_col.append(
            make_label(
                "Real-time package wattage, clock frequency, and active hardware limits.",
                ["view-subtitle"],
            )
        )
        header.append(title_col)

        # Polling rate segmented switcher
        seg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        seg_box.add_css_class("seg-group")
        seg_box.set_valign(Gtk.Align.END)
        seg_box.append(make_label("POLL", ["seg-label"]))
        for ms, text in ((500, "0.5s"), (1000, "1s"), (2000, "2s"), (None, "Pause")):
            btn = Gtk.Button(label=text)
            btn.add_css_class("seg-btn")
            btn.connect("clicked", lambda _b, m=ms: self._select_poll(m))
            self._poll_buttons[ms] = btn
            seg_box.append(btn)
        header.append(seg_box)
        root.append(header)

        # 4 KPI Cards
        kpi_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=13)
        kpi_row.set_homogeneous(True)

        (
            card_tdp,
            self.tdp_chip,
            self.tdp_val,
            self.tdp_bar,
            self.tdp_foot_l,
            self.tdp_foot_r,
        ) = self._build_kpi_card("Current TDP", "W", "Normal", "chip-amber", "#f59e0b", show_marker=True)
        (
            card_freq,
            self.freq_chip,
            self.freq_val,
            self.freq_bar,
            self.freq_foot_l,
            self.freq_foot_r,
        ) = self._build_kpi_card("CPU Frequency", "GHz", "0% load", "chip-sky", "#38bdf8")
        (
            card_pl1,
            self.pl1_chip,
            self.pl1_val,
            self.pl1_bar,
            self.pl1_foot_l,
            self.pl1_foot_r,
        ) = self._build_kpi_card("Current PL1", "W", "Live", "chip-emerald", "#10b981")
        (
            card_pl2,
            self.pl2_chip,
            self.pl2_val,
            self.pl2_bar,
            self.pl2_foot_l,
            self.pl2_foot_r,
        ) = self._build_kpi_card("Current PL2", "W", "Burst cap", "chip-rose", "#f43f5e")

        self.freq_foot_l.set_text(f"Base {hw.base_ghz:.2f} GHz")
        self.freq_foot_r.set_text(f"Boost {hw.boost_ghz:.2f} GHz")
        self.pl1_foot_l.set_text("Sustained limit")
        self.pl2_foot_l.set_text("Short boost limit")

        for c in (card_tdp, card_freq, card_pl1, card_pl2):
            kpi_row.append(c)
        root.append(kpi_row)

        # Quick Profile Switcher Panel
        qp_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        qp_panel.add_css_class("panel-card")
        qp_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        qp_titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        qp_titles.set_hexpand(True)
        qp_titles.append(make_label("Instant Profile Switch", ["panel-title"]))
        qp_titles.append(
            make_label(
                "Click a profile or press Ctrl+1–4 to write PL1 / PL2 immediately.",
                ["panel-sub"],
            )
        )
        qp_head.append(qp_titles)
        edit_btn = Gtk.Button(label="Edit Profiles →")
        edit_btn.add_css_class("text-link-btn")
        edit_btn.set_valign(Gtk.Align.CENTER)
        edit_btn.connect("clicked", lambda _b: self.on_goto_profiles())
        qp_head.append(edit_btn)
        qp_panel.append(qp_head)

        self.quick_grid = Gtk.FlowBox()
        self.quick_grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.quick_grid.set_homogeneous(True)
        self.quick_grid.set_min_children_per_line(2)
        self.quick_grid.set_max_children_per_line(4)
        self.quick_grid.set_row_spacing(10)
        self.quick_grid.set_column_spacing(10)
        qp_panel.append(self.quick_grid)
        root.append(qp_panel)

        # Split bottom row: Chart (left) + Core Clocks (right)
        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        split.set_vexpand(True)

        # Chart Panel
        chart_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        chart_panel.add_css_class("panel-card")
        chart_panel.set_hexpand(True)
        chart_panel.set_vexpand(True)
        chart_panel.set_size_request(480, 272)

        ch_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ch_titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        ch_titles.set_hexpand(True)
        ch_titles.append(make_label("Package Power & Frequency History", ["panel-title"]))
        ch_titles.append(
            make_label("60-second live window with active PL1 and PL2 ceilings", ["panel-sub"])
        )
        ch_head.append(ch_titles)

        legend = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=11)
        legend.set_valign(Gtk.Align.CENTER)
        for sw_cls, lbl_txt in (
            ("swatch-amber", "TDP (W)"),
            ("swatch-sky", "Freq (GHz)"),
            ("swatch-emerald", "PL1"),
            ("swatch-rose", "PL2"),
        ):
            item = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            sw = Gtk.Box()
            sw.add_css_class(sw_cls)
            sw.set_valign(Gtk.Align.CENTER)
            item.append(sw)
            item.append(make_label(lbl_txt, ["legend-label"]))
            legend.append(item)
        ch_head.append(legend)
        chart_panel.append(ch_head)

        self.chart = DualAxisTelemetryChart(history_len=60)
        chart_panel.append(self.chart)
        split.append(chart_panel)

        # Core Clocks Panel
        cores_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        cores_panel.add_css_class("panel-card")
        cores_panel.set_size_request(330, 272)
        cores_panel.set_hexpand(False)

        co_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        co_titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        co_titles.set_hexpand(True)
        core_desc = (
            f"{hw.p_core_count}P + {hw.e_core_count}E core effective frequency"
            if hw.e_core_count > 0
            else f"{hw.physical_cores}-core effective frequency"
        )
        co_titles.append(make_label("Core Clocks", ["panel-title"]))
        co_titles.append(make_label(core_desc, ["panel-sub"]))
        co_head.append(co_titles)
        self.core_peak_lbl = make_label("Peak 0.00 GHz", ["panel-sub", "mono"], xalign=1.0)
        self.core_peak_lbl.set_valign(Gtk.Align.START)
        co_head.append(self.core_peak_lbl)
        cores_panel.append(co_head)

        self.cores_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.cores_box.set_vexpand(True)
        for g in hw.core_groups:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            id_cls = "core-id-e" if g.kind == "E" else "core-id"
            id_lbl = make_label(g.label, [id_cls, "mono"])
            id_lbl.set_size_request(26, -1)
            bar_hex = "#10b981" if g.kind == "E" else "#38bdf8"
            bar = SlimMeterBar(fill_hex=bar_hex, height=9)
            freq_lbl = make_label("0.00 GHz", ["core-freq", "mono"], xalign=1.0)
            freq_lbl.set_size_request(68, -1)
            row.append(id_lbl)
            row.append(bar)
            row.append(freq_lbl)
            self.cores_box.append(row)
            self._core_rows[g.label] = (bar, freq_lbl)
        cores_panel.append(self.cores_box)

        # Register Peek strip
        reg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        reg_box.add_css_class("register-peek")
        reg_box.append(make_label("MSR 0x610", ["reg-label", "mono"]))
        self.msr_hex_lbl = make_label("0x0000000000000000", ["reg-hex", "mono"], xalign=0.5)
        self.msr_hex_lbl.set_hexpand(True)
        self.msr_hex_lbl.set_selectable(True)
        reg_box.append(self.msr_hex_lbl)
        self.latency_chip = make_label("Live", ["chip", "chip-emerald", "mono"])
        reg_box.append(self.latency_chip)
        cores_panel.append(reg_box)

        split.append(cores_panel)
        root.append(split)

        self._set_active_poll_btn(1000)

    def _build_kpi_card(
        self,
        label_text: str,
        unit_text: str,
        chip_text: str,
        chip_cls: str,
        bar_hex: str,
        show_marker: bool = False,
    ) -> tuple[Gtk.Box, Gtk.Label, Gtk.Label, SlimMeterBar, Gtk.Label, Gtk.Label]:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card.add_css_class("metric-card")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl = make_label(label_text, ["metric-label"])
        lbl.set_hexpand(True)
        chip = make_label(chip_text, ["chip", chip_cls])
        top.append(lbl)
        top.append(chip)
        card.append(top)

        val_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        val_lbl = make_label("—", ["metric-value", "mono"])
        unit_lbl = make_label(unit_text, ["metric-unit"])
        unit_lbl.set_valign(Gtk.Align.END)
        unit_lbl.set_margin_bottom(5)
        val_row.append(val_lbl)
        val_row.append(unit_lbl)
        card.append(val_row)

        bar = SlimMeterBar(fill_hex=bar_hex, height=13, show_marker=show_marker)
        card.append(bar)

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fl = make_label("—", ["metric-foot", "mono"])
        fl.set_hexpand(True)
        fr = make_label("—", ["metric-foot", "mono"], xalign=1.0)
        foot.append(fl)
        foot.append(fr)
        card.append(foot)
        return card, chip, val_lbl, bar, fl, fr

    def _set_active_poll_btn(self, ms: int | None) -> None:
        for k, b in self._poll_buttons.items():
            if k == ms:
                b.add_css_class("active")
            else:
                b.remove_css_class("active")

    def _select_poll(self, ms: int | None) -> None:
        self._set_active_poll_btn(ms)
        self.on_poll_change(ms)

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self.chart.set_theme(theme)
        self.tdp_bar.set_theme(theme)
        self.freq_bar.set_theme(theme)
        self.pl1_bar.set_theme(theme)
        self.pl2_bar.set_theme(theme)
        for bar, _ in self._core_rows.values():
            bar.set_theme(theme)

    def sync_poll_selection(self, ms: int | None) -> None:
        self._set_active_poll_btn(ms)

    def rebuild_quick_profiles(self, cfg: AppConfig) -> None:
        child = self.quick_grid.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.quick_grid.remove(child)
            child = nxt

        for idx, p in enumerate(cfg.profiles):
            btn = self._build_quick_card(p, idx, p.id == cfg.active_profile_id)
            self.quick_grid.append(btn)

    def _build_quick_card(self, p: PowerProfile, idx: int, is_active: bool) -> Gtk.Button:
        btn = Gtk.Button()
        btn.add_css_class("qprof-card")
        if is_active:
            btn.add_css_class(f"active-{p.color}")
        btn.connect("clicked", lambda _b, pid=p.id: self.on_apply_profile(pid, "Quick Switch"))

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        top.append(make_dot(f"dot-{p.color}"))
        nm = make_label(p.name, ["qprof-name"])
        nm.set_hexpand(True)
        nm.set_ellipsize(3)  # Pango.EllipsizeMode.END
        top.append(nm)
        if idx < 4:
            top.append(make_label(f"^{idx + 1}", ["qprof-kbd", "mono"]))
        box.append(top)

        lim = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        l1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        l1.append(make_label("PL1", ["qprof-limits", "mono"]))
        l1.append(make_label(f"{p.pl1}W", ["qprof-limits-val", "mono"]))
        l2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        l2.append(make_label("PL2", ["qprof-limits", "mono"]))
        l2.append(make_label(f"{p.pl2}W", ["qprof-limits-val", "mono"]))
        lim.append(l1)
        lim.append(l2)
        box.append(lim)

        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        if is_active:
            st = make_label("● Active", ["qprof-active-tag"])
        else:
            st = make_label(f"{p.tau}s τ", ["qprof-meta", "mono"])
        st.set_hexpand(True)
        meta.append(st)
        if p.outage_default:
            meta.append(make_label("UPS", ["chip", "chip-amber"]))
        box.append(meta)

        btn.set_child(box)
        return btn

    def set_last_latency(self, text: str) -> None:
        self.latency_chip.set_text(text)

    def update_telemetry(
        self,
        sample: TelemetrySample,
        power_hist: list[float],
        freq_hist: list[float],
        active_profile: PowerProfile,
        daemon_online: bool,
    ) -> None:
        is_light = self._theme == "light"
        amber = "#d97706" if is_light else "#f59e0b"
        sky = "#0284c7" if is_light else "#38bdf8"
        emerald = "#059669" if is_light else "#10b981"
        rose = "#e11d48" if is_light else "#f43f5e"

        pl1_live = sample.pl1_w if sample.pl1_w is not None else float(active_profile.pl1)
        pl2_live = sample.pl2_w if sample.pl2_w is not None else float(active_profile.pl2)
        tau_live = sample.tau_s if sample.tau_s is not None else float(active_profile.tau)

        # TDP KPI
        if sample.tdp_w is not None:
            self.tdp_val.set_text(f"{sample.tdp_w:.1f}")
            pct_pl1 = int(round((sample.tdp_w / max(1.0, pl1_live)) * 100.0))
            self.tdp_foot_r.set_text(f"{pct_pl1}% of PL1")
            clamped = sample.tdp_w >= pl1_live * 0.94
            self.tdp_chip.set_text("Clamped" if clamped else "Normal")
            scale_max = max(pl2_live, pl1_live * 1.25, 100.0)
            self.tdp_bar.update(sample.tdp_w / scale_max, pl1_live / scale_max, fill_hex=amber)
        else:
            self.tdp_val.set_text("—")
            self.tdp_foot_r.set_text("RAPL N/A")
            self.tdp_bar.update(0.0, 0.0, fill_hex=amber)

        self.tdp_foot_l.set_text(
            f"Temp {sample.temp_c:.0f}°C" if sample.temp_c is not None else "Temp —"
        )

        # Freq KPI
        self.freq_val.set_text(f"{sample.avg_freq_ghz:.2f}")
        self.freq_chip.set_text(f"{sample.load_pct:.0f}% load")
        max_g = max(self.hw.boost_ghz, 4.0)
        self.freq_bar.update(sample.avg_freq_ghz / max_g, fill_hex=sky)

        # PL1 KPI
        self.pl1_val.set_text(f"{pl1_live:g}")
        synced = abs(pl1_live - active_profile.pl1) <= 1.5
        self.pl1_chip.set_text("Synced" if synced else "HW Limit")
        self.pl1_chip.remove_css_class("chip-emerald")
        self.pl1_chip.remove_css_class("chip-amber")
        self.pl1_chip.add_css_class("chip-emerald" if synced else "chip-amber")
        self.pl1_bar.update(pl1_live / 253.0, fill_hex=emerald)
        self.pl1_foot_r.set_text(f"τ {tau_live:g} s")

        # PL2 KPI
        self.pl2_val.set_text(f"{pl2_live:g}")
        self.pl2_bar.update(pl2_live / 300.0, fill_hex=rose)
        if sample.no_turbo is not None:
            self.pl2_foot_r.set_text("Turbo OFF" if sample.no_turbo else "Turbo ON")
        else:
            self.pl2_foot_r.set_text("Daemon" if daemon_online else "Read-only")

        # Live Chart
        chart_max_g = max(5.0, float(int(self.hw.boost_ghz + 1.3)))
        self.chart.update_data(power_hist, freq_hist, pl1_live, pl2_live, max_ghz=chart_max_g)

        # Core clocks
        self.core_peak_lbl.set_text(f"Peak {sample.peak_freq_ghz:.2f} GHz")
        for label, kind, cur_ghz, c_max_ghz in sample.core_freqs:
            entry = self._core_rows.get(label)
            if entry is not None:
                bar, flbl = entry
                c_hex = emerald if kind == "E" else sky
                bar.update(cur_ghz / max(1.0, c_max_ghz), fill_hex=c_hex)
                flbl.set_text(f"{cur_ghz:.2f} GHz")

        # MSR hex
        self.msr_hex_lbl.set_text(sample.msr_hex)

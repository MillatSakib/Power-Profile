"""Profiles view: saved preset list, full PL1/PL2/Tau/EPP editor, impact preview."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tdp_controller.config import (
    AppConfig,
    EPP_LABELS,
    MAX_PERF_MAX_PCT,
    MAX_PERF_MIN_PCT,
    PL1_MAX_W,
    PL1_MIN_W,
    PL2_MAX_W,
    PL2_MIN_W,
    PowerProfile,
    TAU_MAX_S,
    TAU_MIN_S,
    VALID_COLORS,
    VALID_EPP,
)
from tdp_controller.hardware import HardwareInfo
from tdp_controller.ui.widgets import make_dot, make_label


class ProfilesView(Gtk.ScrolledWindow):
    def __init__(
        self,
        hw: HardwareInfo,
        get_config: Callable[[], AppConfig],
        on_save_profile: Callable[[PowerProfile, bool], None],
        on_new_profile: Callable[[], None],
        on_duplicate_profile: Callable[[str], None],
        on_delete_profile: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.hw = hw
        self.get_config = get_config
        self.on_save_profile = on_save_profile
        self.on_new_profile = on_new_profile
        self.on_duplicate_profile = on_duplicate_profile
        self.on_delete_profile = on_delete_profile

        self._selected_color = "sky"
        self._pending_delete_id: str | None = None
        self._syncing = False
        self._swatch_buttons: dict[str, Gtk.Button] = {}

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
        tcol.append(make_label("Power Profiles", ["view-title"]))
        tcol.append(
            make_label(
                "Configure custom PL1 and PL2 ceilings, turbo behavior, and instant presets.",
                ["view-subtitle"],
            )
        )
        header.append(tcol)
        new_btn = Gtk.Button(label="+ New Profile")
        new_btn.add_css_class("btn-secondary")
        new_btn.set_valign(Gtk.Align.END)
        new_btn.connect("clicked", lambda _b: self.on_new_profile())
        header.append(new_btn)
        root.append(header)

        # 2-column layout
        layout = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        layout.set_vexpand(True)

        # Left list panel
        list_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        list_panel.add_css_class("panel-card")
        list_panel.set_size_request(295, -1)
        list_panel.set_valign(Gtk.Align.START)

        lhead = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl_saved = make_label("SAVED PROFILES", ["reg-label"])
        lbl_saved.set_hexpand(True)
        self.saved_count_lbl = make_label("4 total", ["panel-sub"])
        lhead.append(lbl_saved)
        lhead.append(self.saved_count_lbl)
        list_panel.append(lhead)

        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        list_panel.append(self.list_box)
        layout.append(list_panel)

        # Right editor panel
        editor = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        editor.add_css_class("panel-card")
        editor.set_hexpand(True)

        ehead = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.editor_dot = make_dot("dot-sky", large=True)
        ehead.append(self.editor_dot)
        etitles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        etitles.set_hexpand(True)
        self.editor_heading = make_label("Edit Profile", ["panel-title"])
        etitles.append(self.editor_heading)
        etitles.append(
            make_label("Changes save locally and can apply to hardware instantly.", ["panel-sub"])
        )
        ehead.append(etitles)
        dup_btn = Gtk.Button(label="Duplicate")
        dup_btn.add_css_class("btn-secondary")
        dup_btn.connect("clicked", lambda _b: self._handle_duplicate())
        ehead.append(dup_btn)
        editor.append(ehead)

        div1 = Gtk.Box()
        div1.add_css_class("soft-divider")
        editor.append(div1)

        # Name + Color row
        form_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        name_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        name_col.set_hexpand(True)
        name_col.append(make_label("Profile Name", ["field-label"]))
        self.name_entry = Gtk.Entry()
        self.name_entry.set_max_length(28)
        self.name_entry.set_placeholder_text("e.g. Night Eco")
        self.name_entry.add_css_class("tdp-entry")
        name_col.append(self.name_entry)
        form_row.append(name_col)

        color_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        color_col.append(make_label("Indicator Color", ["field-label"]))
        swatch_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        swatch_row.set_valign(Gtk.Align.CENTER)
        swatch_row.set_vexpand(True)
        for cname in VALID_COLORS:
            sw = Gtk.Button()
            sw.add_css_class("color-swatch")
            sw.add_css_class(f"swatch-bg-{cname}")
            sw.set_tooltip_text(cname.capitalize())
            sw.connect("clicked", lambda _b, c=cname: self._pick_color(c))
            self._swatch_buttons[cname] = sw
            swatch_row.append(sw)
        color_col.append(swatch_row)
        form_row.append(color_col)
        editor.append(form_row)

        # Description
        desc_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        desc_col.append(make_label("Description", ["field-label"]))
        self.desc_entry = Gtk.Entry()
        self.desc_entry.set_max_length(80)
        self.desc_entry.set_placeholder_text("Short note about when to use this power limit")
        self.desc_entry.add_css_class("tdp-entry")
        desc_col.append(self.desc_entry)
        editor.append(desc_col)

        # PL1, PL2, Tau slider cards
        (
            pl1_card,
            self.pl1_spin,
            self.pl1_scale,
        ) = self._build_slider_card(
            "PL1 — Long Duration Power Limit",
            f"Continuous sustained wattage ceiling (CPU base TDP {hw.stock_tdp_w}W)",
            PL1_MIN_W,
            PL1_MAX_W,
            65,
            "W",
            "scale-emerald",
            [f"{PL1_MIN_W}W (UPS)", f"{hw.stock_tdp_w}W (Stock)", "125W", f"{PL1_MAX_W}W (Max)"],
        )
        (
            pl2_card,
            self.pl2_spin,
            self.pl2_scale,
        ) = self._build_slider_card(
            "PL2 — Short Duration Power Limit",
            "Temporary boost ceiling (automatically kept ≥ PL1)",
            PL2_MIN_W,
            PL2_MAX_W,
            110,
            "W",
            "scale-rose",
            [f"{PL2_MIN_W}W", "100W", "200W", f"{PL2_MAX_W}W (Peak)"],
        )
        (
            tau_card,
            self.tau_spin,
            self.tau_scale,
        ) = self._build_slider_card(
            "Tau (τ) — Turbo Time Window",
            "How long CPU can hold PL2 before settling down to PL1",
            TAU_MIN_S,
            TAU_MAX_S,
            28,
            "s",
            "scale-sky",
            [f"{TAU_MIN_S}s", "28s (Std)", "56s", f"{TAU_MAX_S}s"],
        )

        self.pl1_scale.connect("value-changed", self._on_pl1_changed_from_scale)
        self.pl1_spin.connect("value-changed", self._on_pl1_changed_from_spin)
        self.pl2_scale.connect("value-changed", self._on_pl2_changed_from_scale)
        self.pl2_spin.connect("value-changed", self._on_pl2_changed_from_spin)
        self.tau_scale.connect("value-changed", self._on_tau_changed_from_scale)
        self.tau_spin.connect("value-changed", self._on_tau_changed_from_spin)

        editor.append(pl1_card)
        editor.append(pl2_card)
        editor.append(tau_card)

        # Intel pstate tuning row (Max Perf % + EPP)
        tune_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        tune_row.set_homogeneous(True)

        mp_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        mp_col.append(make_label("Max CPU Perf % (intel_pstate)", ["field-label"]))
        self.max_perf_spin = Gtk.SpinButton.new_with_range(MAX_PERF_MIN_PCT, MAX_PERF_MAX_PCT, 5)
        self.max_perf_spin.set_value(100)
        self.max_perf_spin.add_css_class("tdp-spin")
        mp_col.append(self.max_perf_spin)
        tune_row.append(mp_col)

        epp_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        epp_col.append(make_label("Energy Performance Preference (EPP)", ["field-label"]))
        epp_list = Gtk.StringList.new([EPP_LABELS[k] for k in VALID_EPP])
        self.epp_dropdown = Gtk.DropDown(model=epp_list)
        self.epp_dropdown.add_css_class("tdp-dropdown")
        epp_col.append(self.epp_dropdown)
        tune_row.append(epp_col)
        editor.append(tune_row)

        # Switches row
        sw_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        sw_row.set_homogeneous(True)

        turbo_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.no_turbo_switch = Gtk.Switch()
        self.no_turbo_switch.add_css_class("tdp-switch")
        self.no_turbo_switch.set_valign(Gtk.Align.CENTER)
        turbo_box.append(self.no_turbo_switch)
        turbo_box.append(make_label("Disable Turbo Boost (no_turbo)", ["field-label"]))
        sw_row.append(turbo_box)

        outage_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.outage_switch = Gtk.Switch()
        self.outage_switch.add_css_class("tdp-switch")
        self.outage_switch.set_valign(Gtk.Align.CENTER)
        outage_box.append(self.outage_switch)
        outage_box.append(make_label("Mark as default UPS / Eco profile (Ctrl+Alt+E)", ["field-label"]))
        sw_row.append(outage_box)
        editor.append(sw_row)

        # Estimated Impact Strip
        impact = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        impact.add_css_class("impact-strip")
        impact.set_homogeneous(True)
        c1, self.imp_draw_val = self._build_impact_item(f"Max Draw vs Stock ({hw.stock_tdp_w}W)")
        c2, self.imp_temp_val = self._build_impact_item("Est. Load Temp Delta")
        c3, self.imp_ups_val = self._build_impact_item("Est. CPU UPS Backup Gain")
        impact.append(c1)
        impact.append(c2)
        impact.append(c3)
        editor.append(impact)

        # Inline delete confirmation bar
        self.confirm_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.confirm_bar.add_css_class("confirm-bar")
        self.confirm_bar.set_visible(False)
        self.confirm_lbl = make_label("Delete this profile permanently?", [])
        self.confirm_lbl.set_hexpand(True)
        self.confirm_bar.append(self.confirm_lbl)
        cancel_del = Gtk.Button(label="Cancel")
        cancel_del.add_css_class("btn-secondary")
        cancel_del.connect("clicked", lambda _b: self._cancel_delete())
        confirm_del = Gtk.Button(label="Delete")
        confirm_del.add_css_class("btn-danger")
        confirm_del.connect("clicked", lambda _b: self._confirm_delete())
        self.confirm_bar.append(cancel_del)
        self.confirm_bar.append(confirm_del)
        editor.append(self.confirm_bar)

        div2 = Gtk.Box()
        div2.add_css_class("soft-divider")
        editor.append(div2)

        # Footer buttons
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        del_btn = Gtk.Button(label="Delete Profile")
        del_btn.add_css_class("btn-outline-danger")
        del_btn.connect("clicked", lambda _b: self._request_delete(self.get_config().selected_profile_id))
        footer.append(del_btn)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        footer.append(spacer)

        save_btn = Gtk.Button(label="Save Profile")
        save_btn.add_css_class("btn-secondary")
        save_btn.connect("clicked", lambda _b: self._save(False))
        footer.append(save_btn)

        apply_btn = Gtk.Button(label="Save & Apply Now")
        apply_btn.add_css_class("btn-primary")
        apply_btn.connect("clicked", lambda _b: self._save(True))
        footer.append(apply_btn)
        editor.append(footer)

        layout.append(editor)
        root.append(layout)

    def _build_slider_card(
        self,
        title: str,
        hint: str,
        min_v: int,
        max_v: int,
        default_v: int,
        unit: str,
        scale_cls: str,
        ticks: list[str],
    ) -> tuple[Gtk.Box, Gtk.SpinButton, Gtk.Scale]:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("slider-card")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        tbox.set_hexpand(True)
        tbox.append(make_label(title, ["slider-name"]))
        tbox.append(make_label(hint, ["slider-hint"]))
        top.append(tbox)

        sbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        sbox.set_valign(Gtk.Align.CENTER)
        spin = Gtk.SpinButton.new_with_range(min_v, max_v, 1)
        spin.set_value(default_v)
        spin.set_size_request(92, -1)
        spin.add_css_class("tdp-spin")
        sbox.append(spin)
        sbox.append(make_label(unit, ["metric-unit", "mono"]))
        top.append(sbox)
        card.append(top)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, min_v, max_v, 1)
        scale.set_draw_value(False)
        scale.set_value(default_v)
        scale.add_css_class("tdp-scale")
        scale.add_css_class(scale_cls)
        card.append(scale)

        trow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for idx, t in enumerate(ticks):
            xa = 0.0 if idx == 0 else (1.0 if idx == len(ticks) - 1 else 0.5)
            tl = make_label(t, ["slider-ticks", "mono"], xalign=xa)
            tl.set_hexpand(True)
            trow.append(tl)
        card.append(trow)
        return card, spin, scale

    def _build_impact_item(self, label: str) -> tuple[Gtk.Box, Gtk.Label]:
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        col.append(make_label(label, ["impact-label"]))
        val = make_label("—", ["impact-val", "mono"])
        col.append(val)
        return col, val

    def _pick_color(self, color: str) -> None:
        self._selected_color = color
        for c, b in self._swatch_buttons.items():
            if c == color:
                b.add_css_class("active")
            else:
                b.remove_css_class("active")
        for c in VALID_COLORS:
            self.editor_dot.remove_css_class(f"dot-{c}")
        self.editor_dot.add_css_class(f"dot-{color}")

    def _on_pl1_changed_from_scale(self, scale: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._syncing = True
        v = int(round(scale.get_value()))
        self.pl1_spin.set_value(v)
        if self.pl2_spin.get_value() < v:
            self.pl2_spin.set_value(v)
            self.pl2_scale.set_value(v)
        self._syncing = False
        self._update_impact()

    def _on_pl1_changed_from_spin(self, spin: Gtk.SpinButton) -> None:
        if self._syncing:
            return
        self._syncing = True
        v = int(round(spin.get_value()))
        self.pl1_scale.set_value(v)
        if self.pl2_spin.get_value() < v:
            self.pl2_spin.set_value(v)
            self.pl2_scale.set_value(v)
        self._syncing = False
        self._update_impact()

    def _on_pl2_changed_from_scale(self, scale: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._syncing = True
        v = max(int(round(self.pl1_spin.get_value())), int(round(scale.get_value())))
        scale.set_value(v)
        self.pl2_spin.set_value(v)
        self._syncing = False

    def _on_pl2_changed_from_spin(self, spin: Gtk.SpinButton) -> None:
        if self._syncing:
            return
        self._syncing = True
        v = max(int(round(self.pl1_spin.get_value())), int(round(spin.get_value())))
        spin.set_value(v)
        self.pl2_scale.set_value(v)
        self._syncing = False

    def _on_tau_changed_from_scale(self, scale: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._syncing = True
        self.tau_spin.set_value(int(round(scale.get_value())))
        self._syncing = False

    def _on_tau_changed_from_spin(self, spin: Gtk.SpinButton) -> None:
        if self._syncing:
            return
        self._syncing = True
        self.tau_scale.set_value(int(round(spin.get_value())))
        self._syncing = False

    def _update_impact(self) -> None:
        pl1 = max(PL1_MIN_W, int(round(self.pl1_spin.get_value())))
        stock = max(25, self.hw.stock_tdp_w)
        draw_pct = int(round(((pl1 - stock) / stock) * 100))
        temp_delta = int(round((pl1 - stock) * 0.28))
        # Rough whole-PC UPS gain assuming ~45W non-CPU baseline
        ups_gain = max(0.55, min(3.8, (stock + 45.0) / (pl1 + 45.0)))

        self.imp_draw_val.set_text(f"{'+' if draw_pct > 0 else ''}{draw_pct}%")
        self.imp_temp_val.set_text(f"{'+' if temp_delta > 0 else ''}{temp_delta}°C")
        self.imp_ups_val.set_text(f"{ups_gain:.2f}× backup")

        for lbl, good in (
            (self.imp_draw_val, draw_pct <= 0),
            (self.imp_temp_val, temp_delta <= 0),
            (self.imp_ups_val, ups_gain >= 1.05),
        ):
            lbl.remove_css_class("impact-good")
            if good:
                lbl.add_css_class("impact-good")

    def refresh(self) -> None:
        cfg = self.get_config()
        self.saved_count_lbl.set_text(f"{len(cfg.profiles)} total")

        child = self.list_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.list_box.remove(child)
            child = nxt

        for p in cfg.profiles:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            row.add_css_class("plist-row")
            if p.id == cfg.selected_profile_id:
                row.add_css_class("selected")

            sel_btn = Gtk.Button()
            sel_btn.add_css_class("plist-select-btn")
            sel_btn.set_hexpand(True)
            sel_btn.connect("clicked", lambda _b, pid=p.id: self._select_profile(pid))

            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            top.append(make_dot(f"dot-{p.color}"))
            nm = make_label(p.name, ["plist-name"])
            nm.set_hexpand(True)
            nm.set_ellipsize(3)
            top.append(nm)
            if p.outage_default:
                top.append(make_label("UPS", ["chip", "chip-amber"]))
            if p.id == cfg.active_profile_id:
                top.append(make_label("Active", ["chip", "chip-emerald"]))
            inner.append(top)

            sub = make_label(f"PL1 {p.pl1}W · PL2 {p.pl2}W · τ {p.tau}s", ["plist-sub", "mono"])
            sub.set_margin_start(17)
            inner.append(sub)
            sel_btn.set_child(inner)
            row.append(sel_btn)

            del_btn = Gtk.Button(icon_name="user-trash-symbolic")
            del_btn.add_css_class("plist-del-btn")
            del_btn.set_valign(Gtk.Align.CENTER)
            del_btn.set_tooltip_text(f"Delete {p.name}")
            del_btn.connect("clicked", lambda _b, pid=p.id: self._request_delete(pid))
            row.append(del_btn)
            self.list_box.append(row)

        self._populate_editor()

    def _select_profile(self, profile_id: str) -> None:
        cfg = self.get_config()
        cfg.selected_profile_id = profile_id
        self._pending_delete_id = None
        self.confirm_bar.set_visible(False)
        self.refresh()

    def _populate_editor(self) -> None:
        cfg = self.get_config()
        p = cfg.get_profile(cfg.selected_profile_id) or cfg.profiles[0]
        self._syncing = True
        self.editor_heading.set_text(p.name)
        self.name_entry.set_text(p.name)
        self.desc_entry.set_text(p.desc)
        self._pick_color(p.color)
        self.pl1_spin.set_value(p.pl1)
        self.pl1_scale.set_value(p.pl1)
        self.pl2_spin.set_value(p.pl2)
        self.pl2_scale.set_value(p.pl2)
        self.tau_spin.set_value(p.tau)
        self.tau_scale.set_value(p.tau)
        self.max_perf_spin.set_value(p.max_perf_pct)
        epp_idx = VALID_EPP.index(p.epp) if p.epp in VALID_EPP else 0
        self.epp_dropdown.set_selected(epp_idx)
        self.no_turbo_switch.set_active(p.disable_turbo)
        self.outage_switch.set_active(p.outage_default)
        self._syncing = False
        self._update_impact()

    def _save(self, and_apply: bool) -> None:
        cfg = self.get_config()
        target = cfg.get_profile(cfg.selected_profile_id) or cfg.profiles[0]
        epp_idx = self.epp_dropdown.get_selected()
        epp = VALID_EPP[epp_idx] if 0 <= epp_idx < len(VALID_EPP) else "keep"
        updated = PowerProfile(
            id=target.id,
            name=self.name_entry.get_text().strip() or "Custom Profile",
            desc=self.desc_entry.get_text().strip(),
            pl1=int(round(self.pl1_spin.get_value())),
            pl2=int(round(self.pl2_spin.get_value())),
            tau=int(round(self.tau_spin.get_value())),
            clamp=target.clamp,
            disable_turbo=self.no_turbo_switch.get_active(),
            max_perf_pct=int(round(self.max_perf_spin.get_value())),
            epp=epp,
            color=self._selected_color,
            outage_default=self.outage_switch.get_active(),
        ).normalized()
        self.on_save_profile(updated, and_apply)

    def _handle_duplicate(self) -> None:
        self.on_duplicate_profile(self.get_config().selected_profile_id)

    def _request_delete(self, profile_id: str) -> None:
        cfg = self.get_config()
        if len(cfg.profiles) <= 1:
            return
        target = cfg.get_profile(profile_id)
        if not target:
            return
        self._pending_delete_id = profile_id
        cfg.selected_profile_id = profile_id
        self.refresh()
        self.confirm_lbl.set_text(f'Delete "{target.name}" permanently?')
        self.confirm_bar.set_visible(True)

    def _cancel_delete(self) -> None:
        self._pending_delete_id = None
        self.confirm_bar.set_visible(False)

    def _confirm_delete(self) -> None:
        if self._pending_delete_id:
            del_id = self._pending_delete_id
            self._pending_delete_id = None
            self.confirm_bar.set_visible(False)
            self.on_delete_profile(del_id)

    def focus_name(self) -> None:
        self.name_entry.grab_focus()
        self.name_entry.select_region(0, -1)

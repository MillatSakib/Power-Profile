"""GTK4 CSS themes matching the Obsidian Graphite dark and crisp light designs."""

from __future__ import annotations

DARK_CSS = """
window, .app-root {
  background-color: #0f1115;
  color: #f1f3f7;
  font-family: "Noto Sans", "Ubuntu", "DejaVu Sans", sans-serif;
}

headerbar.tdp-header {
  background-color: #0c0e12;
  background-image: none;
  border-bottom: 1px solid rgba(255, 255, 255, 0.07);
  box-shadow: none;
  min-height: 52px;
  padding: 0 10px;
}

headerbar.tdp-header windowcontrols button {
  color: #9aa2b1;
}

.brand-mark-box {
  background-color: transparent;
  border: none;
  padding: 0;
}

.brand-name {
  font-size: 13.5px;
  font-weight: 700;
  color: #f1f3f7;
  letter-spacing: -0.2px;
}

.brand-sub {
  font-size: 11.5px;
  color: #697282;
}

.header-sep {
  background-color: rgba(255, 255, 255, 0.09);
  min-width: 1px;
  min-height: 18px;
  margin: 0 6px;
}

.hw-badge {
  color: #9aa2b1;
  font-size: 12px;
}

.mono {
  font-family: "Noto Mono", "DejaVu Sans Mono", "Liberation Mono", monospace;
  font-feature-settings: "tnum";
}

.status-dot {
  min-width: 7px;
  min-height: 7px;
  border-radius: 999px;
}
.status-online { background-color: #10b981; }
.status-warning { background-color: #f59e0b; }
.status-danger { background-color: #f43f5e; }
.status-muted { background-color: #697282; }

.profile-dot {
  min-width: 9px;
  min-height: 9px;
  border-radius: 999px;
}
.profile-dot-lg {
  min-width: 11px;
  min-height: 11px;
  border-radius: 999px;
}
.dot-emerald { background-color: #10b981; }
.dot-amber { background-color: #f59e0b; }
.dot-sky { background-color: #38bdf8; }
.dot-rose { background-color: #f43f5e; }
.dot-slate { background-color: #94a3b8; }

button.pill-toggle {
  background-color: #15181e;
  background-image: none;
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 999px;
  color: #cbd5e1;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 12px;
  min-height: 30px;
  box-shadow: none;
}
button.pill-toggle:hover {
  background-color: #212630;
  color: #f1f3f7;
}
button.pill-toggle.is-battery {
  background-color: rgba(245, 158, 11, 0.14);
  border-color: rgba(245, 158, 11, 0.42);
  color: #f59e0b;
}

button.btn-eco {
  background-color: rgba(16, 185, 129, 0.14);
  background-image: none;
  border: 1px solid rgba(16, 185, 129, 0.36);
  border-radius: 8px;
  color: #10b981;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 12px;
  min-height: 30px;
  box-shadow: none;
}
button.btn-eco:hover {
  background-color: rgba(16, 185, 129, 0.24);
  border-color: rgba(16, 185, 129, 0.56);
}

button.header-icon-btn {
  background-color: #15181e;
  background-image: none;
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 8px;
  color: #9aa2b1;
  min-width: 30px;
  min-height: 30px;
  padding: 0;
  box-shadow: none;
}
button.header-icon-btn:hover {
  background-color: #212630;
  border-color: rgba(255, 255, 255, 0.16);
  color: #f1f3f7;
}

/* Sidebar */
.sidebar {
  background-color: #0c0e12;
  border-right: 1px solid rgba(255, 255, 255, 0.07);
  padding: 16px 12px;
}

button.nav-item {
  background-color: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 9px;
  color: #9aa2b1;
  font-size: 13px;
  font-weight: 500;
  padding: 8px 11px;
  min-height: 38px;
  box-shadow: none;
}
button.nav-item:hover {
  background-color: #15181e;
  color: #f1f3f7;
}
button.nav-item.active {
  background-color: #1b1f27;
  border-color: rgba(255, 255, 255, 0.13);
  color: #f1f3f7;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
}
button.nav-item.active image {
  color: #38bdf8;
}

.nav-count {
  background-color: #15181e;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 999px;
  color: #7c8596;
  font-size: 11px;
  padding: 1px 7px;
}

.active-summary-card {
  background-color: #15181e;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  padding: 12px;
}
.summary-eyebrow {
  color: #697282;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.7px;
}
.summary-name {
  color: #f1f3f7;
  font-size: 13.5px;
  font-weight: 600;
}
.summary-limits {
  color: #9aa2b1;
  font-size: 11.5px;
}
.sync-label {
  color: #697282;
  font-size: 11.5px;
}
.sync-value {
  color: #10b981;
  font-size: 11.5px;
  font-weight: 500;
}

/* Main Area */
.main-content {
  background-color: #0f1115;
  padding: 16px 24px 18px;
}

.view-title {
  color: #f1f3f7;
  font-size: 21px;
  font-weight: 700;
  letter-spacing: -0.35px;
}
.view-subtitle {
  color: #9aa2b1;
  font-size: 13px;
}

/* Outage banner */
.outage-banner {
  background-color: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.36);
  border-radius: 10px;
  padding: 10px 15px;
  color: #f59e0b;
  font-size: 12.5px;
  font-weight: 500;
}
button.banner-action {
  background-color: transparent;
  background-image: none;
  border: 1px solid rgba(245, 158, 11, 0.5);
  border-radius: 6px;
  color: #f59e0b;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 11px;
  box-shadow: none;
}
button.banner-action:hover {
  background-color: rgba(245, 158, 11, 0.18);
}

/* Daemon warning strip */
.daemon-banner {
  background-color: rgba(56, 189, 248, 0.11);
  border: 1px solid rgba(56, 189, 248, 0.28);
  border-radius: 10px;
  padding: 10px 15px;
  color: #cbd5e1;
  font-size: 12.5px;
}

/* Segmented polling control */
.seg-group {
  background-color: #15181e;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 9px;
  padding: 3px;
}
.seg-label {
  color: #697282;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.6px;
  padding: 0 7px;
}
button.seg-btn {
  background-color: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 6px;
  color: #9aa2b1;
  font-size: 12px;
  font-weight: 500;
  padding: 3px 10px;
  min-height: 25px;
  box-shadow: none;
}
button.seg-btn:hover {
  color: #f1f3f7;
}
button.seg-btn.active {
  background-color: #1f242e;
  border-color: rgba(255, 255, 255, 0.14);
  color: #f1f3f7;
}

/* Surface Panels & KPI Cards */
.metric-card, .panel-card, .table-card {
  background-color: #15181e;
  border: 1px solid rgba(255, 255, 255, 0.075);
  border-radius: 12px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
}
.metric-card {
  padding: 13px 16px;
}
.metric-card:hover {
  border-color: rgba(255, 255, 255, 0.14);
}
.panel-card {
  padding: 14px 17px;
}
.table-card {
  padding: 0;
}
.panel-title {
  color: #f1f3f7;
  font-size: 14.5px;
  font-weight: 600;
}
.panel-sub {
  color: #7c8596;
  font-size: 12px;
}

.metric-label {
  color: #9aa2b1;
  font-size: 12.5px;
  font-weight: 500;
}
.metric-value {
  color: #f1f3f7;
  font-size: 29px;
  font-weight: 600;
  letter-spacing: -0.6px;
}
.metric-unit {
  color: #697282;
  font-size: 13px;
  font-weight: 500;
}
.metric-foot {
  color: #697282;
  font-size: 11.5px;
}

/* Chips */
.chip {
  font-size: 11px;
  font-weight: 600;
  border-radius: 999px;
  padding: 2px 8px;
}
.chip-amber { background-color: rgba(245, 158, 11, 0.15); color: #f59e0b; }
.chip-sky { background-color: rgba(56, 189, 248, 0.15); color: #38bdf8; }
.chip-emerald { background-color: rgba(16, 185, 129, 0.15); color: #10b981; }
.chip-rose { background-color: rgba(244, 63, 94, 0.15); color: #f43f5e; }
.chip-slate { background-color: rgba(148, 163, 184, 0.15); color: #94a3b8; }

/* Quick Profile Cards */
button.qprof-card {
  background-color: #101217;
  background-image: none;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  padding: 10px 13px;
  color: #f1f3f7;
  box-shadow: none;
}
button.qprof-card:hover {
  background-color: #1b1f27;
  border-color: rgba(255, 255, 255, 0.16);
}
button.qprof-card.active-emerald { background-color: #1b1f27; border-color: #10b981; border-width: 1.5px; }
button.qprof-card.active-amber { background-color: #1b1f27; border-color: #f59e0b; border-width: 1.5px; }
button.qprof-card.active-sky { background-color: #1b1f27; border-color: #38bdf8; border-width: 1.5px; }
button.qprof-card.active-rose { background-color: #1b1f27; border-color: #f43f5e; border-width: 1.5px; }
button.qprof-card.active-slate { background-color: #1b1f27; border-color: #94a3b8; border-width: 1.5px; }

.qprof-name {
  color: #f1f3f7;
  font-size: 13px;
  font-weight: 600;
}
.qprof-kbd {
  border: 1px solid rgba(255, 255, 255, 0.11);
  border-radius: 4px;
  color: #7c8596;
  font-size: 10.5px;
  padding: 0 5px;
  background-color: rgba(255, 255, 255, 0.03);
}
.qprof-limits {
  color: #9aa2b1;
  font-size: 12px;
}
.qprof-limits-val {
  color: #e2e8f0;
  font-weight: 600;
}
.qprof-meta {
  color: #697282;
  font-size: 11px;
}
.qprof-active-tag {
  color: #10b981;
  font-size: 11px;
  font-weight: 600;
}

/* Link button */
button.text-link-btn {
  background-color: transparent;
  background-image: none;
  border: none;
  color: #38bdf8;
  font-size: 12.5px;
  font-weight: 500;
  padding: 2px 4px;
  box-shadow: none;
}
button.text-link-btn:hover {
  color: #7dd3fc;
}

/* Legend */
.legend-label {
  color: #9aa2b1;
  font-size: 11.5px;
}
.swatch-amber { background-color: #f59e0b; min-width: 11px; min-height: 3px; border-radius: 2px; }
.swatch-sky { background-color: #38bdf8; min-width: 11px; min-height: 3px; border-radius: 2px; }
.swatch-emerald { background-color: #10b981; min-width: 11px; min-height: 2px; border-radius: 1px; }
.swatch-rose { background-color: #f43f5e; min-width: 11px; min-height: 2px; border-radius: 1px; }

/* Cores & Register Peek */
.core-id {
  color: #7c8596;
  font-size: 11.5px;
}
.core-id-e {
  color: #6ee7b7;
  font-size: 11.5px;
}
.core-freq {
  color: #f1f3f7;
  font-size: 12px;
}
.register-peek {
  background-color: #101217;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 9px;
  padding: 9px 12px;
}
.reg-label {
  color: #697282;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.6px;
}
.reg-hex {
  color: #cbd5e1;
  font-size: 11.5px;
}

/* Profile List Rows */
.plist-row {
  border: 1px solid transparent;
  border-radius: 9px;
  padding: 3px 4px;
}
.plist-row:hover {
  background-color: #1d222b;
}
.plist-row.selected {
  background-color: #1b1f27;
  border-color: rgba(255, 255, 255, 0.14);
}
button.plist-select-btn {
  background: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
  padding: 7px 8px;
  color: #f1f3f7;
}
button.plist-del-btn {
  background: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 7px;
  color: #697282;
  min-width: 28px;
  min-height: 28px;
  padding: 0;
  box-shadow: none;
}
button.plist-del-btn:hover {
  color: #f43f5e;
  background-color: rgba(244, 63, 94, 0.14);
  border-color: rgba(244, 63, 94, 0.30);
}
.plist-name {
  color: #f1f3f7;
  font-size: 13px;
  font-weight: 600;
}
.plist-sub {
  color: #697282;
  font-size: 11.5px;
}

/* Forms & Inputs */
.field-label {
  color: #9aa2b1;
  font-size: 12px;
  font-weight: 500;
}
entry.tdp-entry, spinbutton.tdp-spin {
  background-color: #101217;
  background-image: none;
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 8px;
  color: #f1f3f7;
  min-height: 36px;
  padding: 2px 10px;
  box-shadow: none;
}
entry.tdp-entry:focus, spinbutton.tdp-spin:focus-within {
  border-color: #38bdf8;
}
spinbutton.tdp-spin text {
  color: #f1f3f7;
  font-family: "Noto Mono", "DejaVu Sans Mono", monospace;
  font-weight: 600;
}
spinbutton.tdp-spin button {
  color: #9aa2b1;
  background: transparent;
  border: none;
}

dropdown.tdp-dropdown > button {
  background-color: #101217;
  background-image: none;
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 8px;
  color: #f1f3f7;
  min-height: 35px;
  padding: 0 12px;
  box-shadow: none;
}
dropdown.tdp-dropdown > button:hover {
  border-color: rgba(255, 255, 255, 0.22);
}

/* Slider cards */
.slider-card {
  background-color: #101217;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  padding: 10px 14px;
}
.slider-name {
  color: #f1f3f7;
  font-size: 13px;
  font-weight: 600;
}
.slider-hint {
  color: #697282;
  font-size: 11.5px;
}
.slider-ticks {
  color: #697282;
  font-size: 10.5px;
}

scale.tdp-scale trough {
  background-color: #212630;
  min-height: 5px;
  border-radius: 999px;
}
scale.tdp-scale slider {
  background-color: #f1f3f7;
  border: 2px solid #15181e;
  border-radius: 999px;
  min-width: 16px;
  min-height: 16px;
  margin: -6px 0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.45);
}
scale.scale-emerald highlight { background-color: #10b981; border-radius: 999px; }
scale.scale-rose highlight { background-color: #f43f5e; border-radius: 999px; }
scale.scale-sky highlight { background-color: #38bdf8; border-radius: 999px; }
scale.scale-amber highlight { background-color: #f59e0b; border-radius: 999px; }

/* Color swatch picker */
button.color-swatch {
  border-radius: 999px;
  min-width: 24px;
  min-height: 24px;
  padding: 0;
  border: 2px solid transparent;
  box-shadow: none;
}
button.color-swatch.swatch-bg-emerald { background-color: #10b981; }
button.color-swatch.swatch-bg-amber { background-color: #f59e0b; }
button.color-swatch.swatch-bg-sky { background-color: #38bdf8; }
button.color-swatch.swatch-bg-rose { background-color: #f43f5e; }
button.color-swatch.swatch-bg-slate { background-color: #94a3b8; }
button.color-swatch.active {
  border-color: #f1f3f7;
  box-shadow: 0 0 0 2px #15181e;
}

/* Native Switch styling */
switch.tdp-switch {
  background-color: #212630;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 999px;
  min-width: 40px;
  min-height: 22px;
}
switch.tdp-switch:checked {
  background-color: #10b981;
  border-color: #10b981;
}
switch.tdp-switch slider {
  background-color: #cbd5e1;
  border-radius: 999px;
  min-width: 16px;
  min-height: 16px;
  margin: 2px;
}
switch.tdp-switch:checked slider {
  background-color: #ffffff;
}

/* Impact strip */
.impact-strip {
  background-color: #1b1f27;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  padding: 12px 16px;
}
.impact-label {
  color: #7c8596;
  font-size: 11px;
}
.impact-val {
  color: #f1f3f7;
  font-size: 14px;
  font-weight: 600;
}
.impact-good {
  color: #10b981;
}

/* Confirm bar */
.confirm-bar {
  background-color: rgba(244, 63, 94, 0.14);
  border: 1px solid rgba(244, 63, 94, 0.34);
  border-radius: 9px;
  padding: 10px 14px;
  color: #fb7185;
  font-size: 12.5px;
}

/* Buttons */
button.btn-primary {
  background-color: #f1f3f7;
  background-image: none;
  color: #0f1115;
  border: 1px solid transparent;
  border-radius: 9px;
  font-size: 13px;
  font-weight: 600;
  padding: 6px 15px;
  min-height: 35px;
  box-shadow: none;
}
button.btn-primary:hover {
  background-color: #dfe4ec;
}
button.btn-secondary {
  background-color: #1b1f27;
  background-image: none;
  color: #f1f3f7;
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 9px;
  font-size: 12.5px;
  font-weight: 600;
  padding: 5px 14px;
  min-height: 34px;
  box-shadow: none;
}
button.btn-secondary:hover {
  background-color: #252b36;
}
button.btn-danger {
  background-color: #f43f5e;
  background-image: none;
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 8px;
  font-size: 12.5px;
  font-weight: 600;
  padding: 5px 13px;
  min-height: 31px;
  box-shadow: none;
}
button.btn-outline-danger {
  background-color: rgba(244, 63, 94, 0.13);
  background-image: none;
  color: #fb7185;
  border: 1px solid rgba(244, 63, 94, 0.34);
  border-radius: 9px;
  font-size: 12.5px;
  font-weight: 600;
  padding: 5px 13px;
  min-height: 34px;
  box-shadow: none;
}
button.btn-outline-danger:hover {
  background-color: rgba(244, 63, 94, 0.22);
}

/* Borders & Dividers */
.soft-divider {
  background-color: rgba(255, 255, 255, 0.07);
  min-height: 1px;
}

.kbd-combo {
  background-color: #101217;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 6px;
  color: #f1f3f7;
  font-size: 11.5px;
  padding: 4px 9px;
}

/* Arch callout */
.arch-callout {
  background-color: rgba(56, 189, 248, 0.11);
  border: 1px solid rgba(56, 189, 248, 0.26);
  border-radius: 12px;
  padding: 13px 16px;
}
.arch-title {
  color: #f1f3f7;
  font-size: 12.5px;
  font-weight: 600;
}
.arch-body {
  color: #9aa2b1;
  font-size: 12px;
}

/* Log Table */
.table-header {
  background-color: #0c0e12;
  border-bottom: 1px solid rgba(255, 255, 255, 0.07);
  padding: 10px 16px;
}
.table-th {
  color: #697282;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.6px;
}
.table-row {
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  padding: 10px 16px;
}
.table-row:hover {
  background-color: #1b1f27;
}
.table-cell {
  color: #f1f3f7;
  font-size: 12.5px;
}
.table-cell-muted {
  color: #7c8596;
  font-size: 12px;
}

.toast-box {
  background-color: #1e232d;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 10px;
  padding: 10px 16px;
  color: #f1f3f7;
  font-size: 12.5px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
}

scrollbar slider {
  background-color: rgba(255, 255, 255, 0.16);
  border-radius: 999px;
  min-width: 6px;
  min-height: 6px;
}
scrollbar slider:hover {
  background-color: rgba(255, 255, 255, 0.28);
}
"""

LIGHT_CSS = """
window, .app-root {
  background-color: #f7f8fb;
  color: #111827;
  font-family: "Noto Sans", "Ubuntu", "DejaVu Sans", sans-serif;
}

headerbar.tdp-header {
  background-color: #f0f2f6;
  background-image: none;
  border-bottom: 1px solid rgba(15, 23, 42, 0.09);
  box-shadow: none;
  min-height: 52px;
  padding: 0 10px;
}

headerbar.tdp-header windowcontrols button {
  color: #4b5563;
}

.brand-mark-box {
  background-color: transparent;
  border: none;
  padding: 0;
}

.brand-name {
  font-size: 13.5px;
  font-weight: 700;
  color: #111827;
  letter-spacing: -0.2px;
}
.brand-sub {
  font-size: 11.5px;
  color: #6b7280;
}
.header-sep {
  background-color: rgba(15, 23, 42, 0.10);
  min-width: 1px;
  min-height: 18px;
  margin: 0 6px;
}
.hw-badge {
  color: #4b5563;
  font-size: 12px;
}
.mono {
  font-family: "Noto Mono", "DejaVu Sans Mono", "Liberation Mono", monospace;
  font-feature-settings: "tnum";
}

.status-dot { min-width: 7px; min-height: 7px; border-radius: 999px; }
.status-online { background-color: #059669; }
.status-warning { background-color: #d97706; }
.status-danger { background-color: #e11d48; }
.status-muted { background-color: #6b7280; }

.profile-dot { min-width: 9px; min-height: 9px; border-radius: 999px; }
.profile-dot-lg { min-width: 11px; min-height: 11px; border-radius: 999px; }
.dot-emerald { background-color: #059669; }
.dot-amber { background-color: #d97706; }
.dot-sky { background-color: #0284c7; }
.dot-rose { background-color: #e11d48; }
.dot-slate { background-color: #64748b; }

button.pill-toggle {
  background-color: #ffffff;
  background-image: none;
  border: 1px solid rgba(15, 23, 42, 0.15);
  border-radius: 999px;
  color: #374151;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 12px;
  min-height: 30px;
  box-shadow: none;
}
button.pill-toggle:hover { background-color: #ebeff5; color: #111827; }
button.pill-toggle.is-battery {
  background-color: rgba(217, 119, 6, 0.12);
  border-color: rgba(217, 119, 6, 0.45);
  color: #b45309;
}

button.btn-eco {
  background-color: rgba(5, 150, 105, 0.12);
  background-image: none;
  border: 1px solid rgba(5, 150, 105, 0.35);
  border-radius: 8px;
  color: #059669;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 12px;
  min-height: 30px;
  box-shadow: none;
}
button.btn-eco:hover { background-color: rgba(5, 150, 105, 0.20); }

button.header-icon-btn {
  background-color: #ffffff;
  background-image: none;
  border: 1px solid rgba(15, 23, 42, 0.11);
  border-radius: 8px;
  color: #4b5563;
  min-width: 30px;
  min-height: 30px;
  padding: 0;
  box-shadow: none;
}
button.header-icon-btn:hover { background-color: #ebeff5; color: #111827; }

.sidebar {
  background-color: #f0f2f6;
  border-right: 1px solid rgba(15, 23, 42, 0.08);
  padding: 16px 12px;
}
button.nav-item {
  background-color: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 9px;
  color: #4b5563;
  font-size: 13px;
  font-weight: 500;
  padding: 8px 11px;
  min-height: 38px;
  box-shadow: none;
}
button.nav-item:hover { background-color: #e6eaf2; color: #111827; }
button.nav-item.active {
  background-color: #ffffff;
  border-color: rgba(15, 23, 42, 0.13);
  color: #111827;
}
button.nav-item.active image { color: #0284c7; }
.nav-count {
  background-color: #e6eaf2;
  border: 1px solid rgba(15, 23, 42, 0.09);
  border-radius: 999px;
  color: #4b5563;
  font-size: 11px;
  padding: 1px 7px;
}

.active-summary-card {
  background-color: #ffffff;
  border: 1px solid rgba(15, 23, 42, 0.09);
  border-radius: 12px;
  padding: 12px;
}
.summary-eyebrow { color: #6b7280; font-size: 10.5px; font-weight: 600; letter-spacing: 0.7px; }
.summary-name { color: #111827; font-size: 13.5px; font-weight: 600; }
.summary-limits { color: #4b5563; font-size: 11.5px; }
.sync-label { color: #6b7280; font-size: 11.5px; }
.sync-value { color: #059669; font-size: 11.5px; font-weight: 500; }

.main-content { background-color: #f7f8fb; padding: 16px 24px 18px; }
.view-title { color: #111827; font-size: 21px; font-weight: 700; letter-spacing: -0.35px; }
.view-subtitle { color: #4b5563; font-size: 13px; }

.outage-banner {
  background-color: rgba(217, 119, 6, 0.12);
  border: 1px solid rgba(217, 119, 6, 0.36);
  border-radius: 10px;
  padding: 10px 15px;
  color: #b45309;
  font-size: 12.5px;
  font-weight: 500;
}
button.banner-action {
  background-color: transparent;
  background-image: none;
  border: 1px solid rgba(217, 119, 6, 0.5);
  border-radius: 6px;
  color: #b45309;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 11px;
  box-shadow: none;
}

.daemon-banner {
  background-color: rgba(2, 132, 199, 0.10);
  border: 1px solid rgba(2, 132, 199, 0.25);
  border-radius: 10px;
  padding: 10px 15px;
  color: #1f2937;
  font-size: 12.5px;
}

.seg-group {
  background-color: #ebeff5;
  border: 1px solid rgba(15, 23, 42, 0.09);
  border-radius: 9px;
  padding: 3px;
}
.seg-label { color: #6b7280; font-size: 10.5px; font-weight: 600; letter-spacing: 0.6px; padding: 0 7px; }
button.seg-btn {
  background-color: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 6px;
  color: #4b5563;
  font-size: 12px;
  font-weight: 500;
  padding: 3px 10px;
  min-height: 25px;
  box-shadow: none;
}
button.seg-btn.active {
  background-color: #ffffff;
  border-color: rgba(15, 23, 42, 0.14);
  color: #111827;
}

.metric-card, .panel-card, .table-card {
  background-color: #ffffff;
  border: 1px solid rgba(15, 23, 42, 0.09);
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.metric-card { padding: 13px 16px; }
.panel-card { padding: 14px 17px; }
.table-card { padding: 0; }
.panel-title { color: #111827; font-size: 14.5px; font-weight: 600; }
.panel-sub { color: #6b7280; font-size: 12px; }
.metric-label { color: #4b5563; font-size: 12.5px; font-weight: 500; }
.metric-value { color: #111827; font-size: 29px; font-weight: 600; letter-spacing: -0.6px; }
.metric-unit { color: #6b7280; font-size: 13px; font-weight: 500; }
.metric-foot { color: #6b7280; font-size: 11.5px; }

.chip { font-size: 11px; font-weight: 600; border-radius: 999px; padding: 2px 8px; }
.chip-amber { background-color: rgba(217, 119, 6, 0.12); color: #b45309; }
.chip-sky { background-color: rgba(2, 132, 199, 0.12); color: #0284c7; }
.chip-emerald { background-color: rgba(5, 150, 105, 0.12); color: #059669; }
.chip-rose { background-color: rgba(225, 29, 72, 0.12); color: #e11d48; }
.chip-slate { background-color: rgba(100, 116, 139, 0.14); color: #475569; }

button.qprof-card {
  background-color: #f4f6fa;
  background-image: none;
  border: 1px solid rgba(15, 23, 42, 0.09);
  border-radius: 10px;
  padding: 10px 13px;
  color: #111827;
  box-shadow: none;
}
button.qprof-card:hover { background-color: #ebeff5; border-color: rgba(15, 23, 42, 0.16); }
button.qprof-card.active-emerald { background-color: #ffffff; border-color: #059669; border-width: 1.5px; }
button.qprof-card.active-amber { background-color: #ffffff; border-color: #d97706; border-width: 1.5px; }
button.qprof-card.active-sky { background-color: #ffffff; border-color: #0284c7; border-width: 1.5px; }
button.qprof-card.active-rose { background-color: #ffffff; border-color: #e11d48; border-width: 1.5px; }
button.qprof-card.active-slate { background-color: #ffffff; border-color: #64748b; border-width: 1.5px; }

.qprof-name { color: #111827; font-size: 13px; font-weight: 600; }
.qprof-kbd { border: 1px solid rgba(15, 23, 42, 0.14); border-radius: 4px; color: #6b7280; font-size: 10.5px; padding: 0 5px; background-color: #ffffff; }
.qprof-limits { color: #4b5563; font-size: 12px; }
.qprof-limits-val { color: #111827; font-weight: 600; }
.qprof-meta { color: #6b7280; font-size: 11px; }
.qprof-active-tag { color: #059669; font-size: 11px; font-weight: 600; }

button.text-link-btn { background: transparent; background-image: none; border: none; color: #0284c7; font-size: 12.5px; font-weight: 500; box-shadow: none; }
.legend-label { color: #4b5563; font-size: 11.5px; }
.swatch-amber { background-color: #d97706; min-width: 11px; min-height: 3px; border-radius: 2px; }
.swatch-sky { background-color: #0284c7; min-width: 11px; min-height: 3px; border-radius: 2px; }
.swatch-emerald { background-color: #059669; min-width: 11px; min-height: 2px; border-radius: 1px; }
.swatch-rose { background-color: #e11d48; min-width: 11px; min-height: 2px; border-radius: 1px; }

.core-id { color: #6b7280; font-size: 11.5px; }
.core-id-e { color: #059669; font-size: 11.5px; }
.core-freq { color: #111827; font-size: 12px; }
.register-peek { background-color: #f4f6fa; border: 1px solid rgba(15, 23, 42, 0.09); border-radius: 9px; padding: 9px 12px; }
.reg-label { color: #6b7280; font-size: 10.5px; font-weight: 600; letter-spacing: 0.6px; }
.reg-hex { color: #374151; font-size: 11.5px; }

.plist-row { border: 1px solid transparent; border-radius: 9px; padding: 3px 4px; }
.plist-row:hover { background-color: #ebeff5; }
.plist-row.selected { background-color: #e6ebf4; border-color: rgba(15, 23, 42, 0.14); }
button.plist-select-btn { background: transparent; background-image: none; border: none; box-shadow: none; padding: 7px 8px; color: #111827; }
button.plist-del-btn { background: transparent; background-image: none; border: 1px solid transparent; border-radius: 7px; color: #6b7280; min-width: 28px; min-height: 28px; padding: 0; box-shadow: none; }
button.plist-del-btn:hover { color: #e11d48; background-color: rgba(225, 29, 72, 0.11); }
.plist-name { color: #111827; font-size: 13px; font-weight: 600; }
.plist-sub { color: #6b7280; font-size: 11.5px; }

.field-label { color: #4b5563; font-size: 12px; font-weight: 500; }
entry.tdp-entry, spinbutton.tdp-spin {
  background-color: #f4f6fa;
  background-image: none;
  border: 1px solid rgba(15, 23, 42, 0.15);
  border-radius: 8px;
  color: #111827;
  min-height: 36px;
  padding: 2px 10px;
  box-shadow: none;
}
entry.tdp-entry:focus, spinbutton.tdp-spin:focus-within { border-color: #0284c7; }
spinbutton.tdp-spin text { color: #111827; font-family: "Noto Mono", "DejaVu Sans Mono", monospace; font-weight: 600; }
dropdown.tdp-dropdown > button {
  background-color: #f4f6fa;
  background-image: none;
  border: 1px solid rgba(15, 23, 42, 0.15);
  border-radius: 8px;
  color: #111827;
  min-height: 35px;
  padding: 0 12px;
  box-shadow: none;
}

.slider-card { background-color: #f4f6fa; border: 1px solid rgba(15, 23, 42, 0.09); border-radius: 10px; padding: 10px 14px; }
.slider-name { color: #111827; font-size: 13px; font-weight: 600; }
.slider-hint { color: #6b7280; font-size: 11.5px; }
.slider-ticks { color: #6b7280; font-size: 10.5px; }
scale.tdp-scale trough { background-color: #dce2ec; min-height: 5px; border-radius: 999px; }
scale.tdp-scale slider { background-color: #111827; border: 2px solid #ffffff; border-radius: 999px; min-width: 16px; min-height: 16px; margin: -6px 0; }
scale.scale-emerald highlight { background-color: #059669; border-radius: 999px; }
scale.scale-rose highlight { background-color: #e11d48; border-radius: 999px; }
scale.scale-sky highlight { background-color: #0284c7; border-radius: 999px; }
scale.scale-amber highlight { background-color: #d97706; border-radius: 999px; }

button.color-swatch { border-radius: 999px; min-width: 24px; min-height: 24px; padding: 0; border: 2px solid transparent; box-shadow: none; }
button.color-swatch.swatch-bg-emerald { background-color: #059669; }
button.color-swatch.swatch-bg-amber { background-color: #d97706; }
button.color-swatch.swatch-bg-sky { background-color: #0284c7; }
button.color-swatch.swatch-bg-rose { background-color: #e11d48; }
button.color-swatch.swatch-bg-slate { background-color: #64748b; }
button.color-swatch.active { border-color: #111827; box-shadow: 0 0 0 2px #ffffff; }

switch.tdp-switch { background-color: #d7dee8; border: 1px solid rgba(15, 23, 42, 0.14); border-radius: 999px; min-width: 40px; min-height: 22px; }
switch.tdp-switch:checked { background-color: #059669; border-color: #059669; }
switch.tdp-switch slider { background-color: #ffffff; border-radius: 999px; min-width: 16px; min-height: 16px; margin: 2px; }

.impact-strip { background-color: #f4f6fa; border: 1px solid rgba(15, 23, 42, 0.09); border-radius: 10px; padding: 12px 16px; }
.impact-label { color: #6b7280; font-size: 11px; }
.impact-val { color: #111827; font-size: 14px; font-weight: 600; }
.impact-good { color: #059669; }

.confirm-bar { background-color: rgba(225, 29, 72, 0.10); border: 1px solid rgba(225, 29, 72, 0.30); border-radius: 9px; padding: 10px 14px; color: #be123c; font-size: 12.5px; }

button.btn-primary { background-color: #111827; background-image: none; color: #ffffff; border: 1px solid transparent; border-radius: 9px; font-size: 13px; font-weight: 600; padding: 6px 15px; min-height: 35px; box-shadow: none; }
button.btn-primary:hover { background-color: #1f2937; }
button.btn-secondary { background-color: #f4f6fa; background-image: none; color: #111827; border: 1px solid rgba(15, 23, 42, 0.15); border-radius: 9px; font-size: 12.5px; font-weight: 600; padding: 5px 14px; min-height: 34px; box-shadow: none; }
button.btn-secondary:hover { background-color: #ebeff5; }
button.btn-danger { background-color: #e11d48; background-image: none; color: #ffffff; border: 1px solid transparent; border-radius: 8px; font-size: 12.5px; font-weight: 600; padding: 5px 13px; min-height: 31px; box-shadow: none; }
button.btn-outline-danger { background-color: rgba(225, 29, 72, 0.10); background-image: none; color: #e11d48; border: 1px solid rgba(225, 29, 72, 0.30); border-radius: 9px; font-size: 12.5px; font-weight: 600; padding: 5px 13px; min-height: 34px; box-shadow: none; }

.soft-divider { background-color: rgba(15, 23, 42, 0.08); min-height: 1px; }
.kbd-combo { background-color: #f4f6fa; border: 1px solid rgba(15, 23, 42, 0.15); border-radius: 6px; color: #111827; font-size: 11.5px; padding: 4px 9px; }

.arch-callout { background-color: rgba(2, 132, 199, 0.09); border: 1px solid rgba(2, 132, 199, 0.24); border-radius: 12px; padding: 13px 16px; }
.arch-title { color: #111827; font-size: 12.5px; font-weight: 600; }
.arch-body { color: #4b5563; font-size: 12px; }

.table-header { background-color: #f0f2f6; border-bottom: 1px solid rgba(15, 23, 42, 0.08); padding: 10px 16px; }
.table-th { color: #6b7280; font-size: 11px; font-weight: 600; letter-spacing: 0.6px; }
.table-row { border-bottom: 1px solid rgba(15, 23, 42, 0.06); padding: 10px 16px; }
.table-row:hover { background-color: #f4f6fa; }
.table-cell { color: #111827; font-size: 12.5px; }
.table-cell-muted { color: #6b7280; font-size: 12px; }

.toast-box {
  background-color: #111827;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 10px;
  padding: 10px 16px;
  color: #ffffff;
  font-size: 12.5px;
  box-shadow: 0 12px 28px rgba(15, 23, 42, 0.28);
}

scrollbar slider { background-color: rgba(15, 23, 42, 0.2); border-radius: 999px; min-width: 6px; min-height: 6px; }
"""

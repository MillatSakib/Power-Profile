"""Custom Cairo-backed native GTK4 widgets (rendered via Gdk.MemoryTexture).

Note: Rendering with pycairo into an ARGB32 ImageSurface and converting to
Gdk.MemoryTexture avoids any dependency on python3-gi-cairo while providing
razor-sharp HiDPI anti-aliased charts, meter bars, and logo rendering.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Sequence

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402


def _hex_rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0


def _surface_to_texture(surf: cairo.ImageSurface) -> Gdk.MemoryTexture:
    surf.flush()
    raw = bytes(surf.get_data())
    gbytes = GLib.Bytes.new(raw)
    return Gdk.MemoryTexture.new(
        surf.get_width(),
        surf.get_height(),
        Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
        gbytes,
        surf.get_stride(),
    )


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    if w <= 0 or h <= 0:
        return
    r = min(r, w / 2.0, h / 2.0)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def _trace_smooth_curve(
    ctx: cairo.Context,
    pts: list[tuple[float, float]],
    y_min: float | None = None,
    y_max: float | None = None,
) -> None:
    if not pts:
        return
    ctx.move_to(pts[0][0], pts[0][1])
    if len(pts) == 1:
        return
    if len(pts) == 2:
        ctx.line_to(pts[1][0], pts[1][1])
        return
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else pts[i + 1]
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        if y_min is not None and y_max is not None:
            c1y = max(y_min, min(y_max, c1y))
            c2y = max(y_min, min(y_max, c2y))
        ctx.curve_to(c1x, c1y, c2x, c2y, p2[0], p2[1])


def make_logo_picture(size: int = 24) -> Gtk.Image:
    svg_path = Path(__file__).resolve().parent.parent.parent / "assets" / "tdp-controller.svg"
    if svg_path.is_file():
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(str(svg_path), size * 2, size * 2)
            tex = Gdk.Texture.new_for_pixbuf(pb)
            img = Gtk.Image.new_from_paintable(tex)
            img.set_pixel_size(size)
            return img
        except Exception:
            pass
    img = Gtk.Image.new_from_icon_name("preferences-system-power-symbolic")
    img.set_pixel_size(size)
    return img


class SlimMeterBar(Gtk.Picture):
    """Sleek rounded meter bar with optional vertical PL1 ceiling tick marker."""

    def __init__(self, fill_hex: str = "#f59e0b", height: int = 12, show_marker: bool = False) -> None:
        super().__init__()
        self._fill_hex = fill_hex
        self._height = height
        self._show_marker = show_marker
        self._ratio = 0.0
        self._marker_ratio = 0.0
        self._theme = "dark"
        self._last_w = 0
        self.set_hexpand(True)
        self.set_can_shrink(True)
        self.set_content_fit(Gtk.ContentFit.FILL)
        self.set_size_request(120, height)
        self.redraw()

    def set_theme(self, theme: str) -> None:
        if theme != self._theme:
            self._theme = theme
            self.redraw()

    def update(self, ratio: float, marker_ratio: float = 0.0, fill_hex: str | None = None) -> None:
        self._ratio = max(0.0, min(1.0, float(ratio)))
        self._marker_ratio = max(0.0, min(1.0, float(marker_ratio)))
        if fill_hex is not None:
            self._fill_hex = fill_hex
        self.redraw()

    def redraw(self) -> None:
        alloc_w = self.get_width()
        w = max(180, alloc_w if alloc_w > 40 else 240)
        h = self._height
        scale = max(1, self.get_scale_factor() or 1)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * scale, h * scale)
        ctx = cairo.Context(surf)
        ctx.scale(scale, scale)

        track_h = 5.0 if self._height >= 10 else 6.0
        ty = (h - track_h) / 2.0

        # Track
        if self._theme == "light":
            ctx.set_source_rgba(0.08, 0.12, 0.20, 0.10)
        else:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.09)
        _rounded_rect(ctx, 0, ty, w, track_h, track_h / 2.0)
        ctx.fill()

        # Fill
        fw = w * self._ratio
        if fw > 1.0:
            r, g, b = _hex_rgb(self._fill_hex)
            ctx.set_source_rgb(r, g, b)
            _rounded_rect(ctx, 0, ty, max(track_h, fw), track_h, track_h / 2.0)
            ctx.fill()

        # Optional vertical PL1 marker tick
        if self._show_marker and self._marker_ratio > 0.01:
            mx = max(1.0, min(w - 2.0, w * self._marker_ratio - 1.0))
            if self._theme == "light":
                ctx.set_source_rgba(0.07, 0.09, 0.15, 0.78)
            else:
                ctx.set_source_rgba(0.95, 0.96, 0.98, 0.85)
            _rounded_rect(ctx, mx, ty - 3.0, 2.0, track_h + 6.0, 1.0)
            ctx.fill()

        self.set_paintable(_surface_to_texture(surf))


class DualAxisTelemetryChart(Gtk.Picture):
    """60-second live Package Power (W) & Frequency (GHz) dual-axis Cairo chart."""

    def __init__(self, history_len: int = 60) -> None:
        super().__init__()
        self._history_len = history_len
        self._power: list[float] = []
        self._freq: list[float] = []
        self._pl1: float = 65.0
        self._pl2: float = 110.0
        self._max_ghz: float = 6.0
        self._theme: str = "dark"
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_can_shrink(True)
        self.set_content_fit(Gtk.ContentFit.FILL)
        self.set_size_request(380, 198)
        self.redraw()

    def set_theme(self, theme: str) -> None:
        if theme != self._theme:
            self._theme = theme
            self.redraw()

    def update_data(
        self,
        power: Sequence[float],
        freq: Sequence[float],
        pl1_w: float,
        pl2_w: float,
        max_ghz: float = 6.0,
    ) -> None:
        self._power = [float(x) for x in power]
        self._freq = [float(x) for x in freq]
        self._pl1 = max(1.0, float(pl1_w))
        self._pl2 = max(self._pl1, float(pl2_w))
        self._max_ghz = max(4.0, float(max_ghz))
        self.redraw()

    def redraw(self) -> None:
        alloc_w = self.get_width()
        alloc_h = self.get_height()
        w = max(440, alloc_w if alloc_w > 120 else 620)
        h = max(195, alloc_h if alloc_h > 100 else 235)
        scale = max(1, self.get_scale_factor() or 1)

        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * scale, h * scale)
        ctx = cairo.Context(surf)
        ctx.scale(scale, scale)

        is_light = self._theme == "light"
        grid_rgba = (0.06, 0.09, 0.16, 0.08) if is_light else (1.0, 1.0, 1.0, 0.065)
        text_rgb = _hex_rgb("#6b7280" if is_light else "#737d8f")
        amber = _hex_rgb("#d97706" if is_light else "#f59e0b")
        sky = _hex_rgb("#0284c7" if is_light else "#38bdf8")
        emerald = _hex_rgb("#059669" if is_light else "#10b981")
        rose = _hex_rgb("#e11d48" if is_light else "#f43f5e")

        pad_l, pad_r, pad_t, pad_b = 46.0, 44.0, 18.0, 26.0
        plot_w = max(100.0, w - pad_l - pad_r)
        plot_h = max(80.0, h - pad_t - pad_b)

        peak_p = max(self._power) if self._power else 0.0
        raw_max_w = max(self._pl2 * 1.15, peak_p * 1.15, 40.0)
        step_round = 25 if raw_max_w <= 100 else 50
        max_w = float(math.ceil(raw_max_w / step_round) * step_round)
        max_g = self._max_ghz

        ctx.select_font_face("Noto Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(10.5)

        # Horizontal grid & dual axis labels
        steps = 4
        ctx.set_line_width(1.0)
        for i in range(steps + 1):
            y = pad_t + (plot_h / steps) * i
            ctx.set_source_rgba(*grid_rgba)
            ctx.move_to(pad_l, y)
            ctx.line_to(pad_l + plot_w, y)
            ctx.stroke()

            w_val = int(round(max_w * (1.0 - i / steps)))
            w_txt = f"{w_val}W"
            ext = ctx.text_extents(w_txt)
            ctx.set_source_rgb(*text_rgb)
            ctx.move_to(pad_l - 8.0 - ext.width, y + 3.5)
            ctx.show_text(w_txt)

            g_val = max_g * (1.0 - i / steps)
            g_txt = f"{g_val:.1f}G"
            ctx.move_to(pad_l + plot_w + 8.0, y + 3.5)
            ctx.show_text(g_txt)

        # X-axis labels
        ctx.set_source_rgb(*text_rgb)
        ctx.move_to(pad_l - 8.0, h - 6.0)
        ctx.show_text("-60s")
        mid_txt = "-30s"
        ext = ctx.text_extents(mid_txt)
        ctx.move_to(pad_l + plot_w / 2.0 - ext.width / 2.0, h - 6.0)
        ctx.show_text(mid_txt)
        now_txt = "Now"
        ext = ctx.text_extents(now_txt)
        ctx.move_to(pad_l + plot_w - ext.width, h - 6.0)
        ctx.show_text(now_txt)

        def map_x(idx: int, total: int) -> float:
            if total <= 1:
                return pad_l + plot_w
            offset = self._history_len - total
            return pad_l + ((idx + offset) / max(1, self._history_len - 1)) * plot_w

        def map_w(val: float) -> float:
            return pad_t + plot_h - max(0.0, min(1.0, val / max_w)) * plot_h

        def map_f(val: float) -> float:
            return pad_t + plot_h - max(0.0, min(1.0, val / max_g)) * plot_h

        def _draw_tag(text: str, x: float, baseline_y: float, rgb: tuple[float, float, float]) -> None:
            ext = ctx.text_extents(text)
            bx = x - 4.0
            by = baseline_y - ext.height - 2.5
            bw = ext.width + 8.0
            bh = ext.height + 5.5
            if is_light:
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.88)
            else:
                ctx.set_source_rgba(0.082, 0.094, 0.118, 0.88)
            _rounded_rect(ctx, bx, by, bw, bh, 3.0)
            ctx.fill()
            ctx.set_source_rgb(*rgb)
            ctx.move_to(x, baseline_y)
            ctx.show_text(text)

        # PL2 dashed line
        y_pl2 = map_w(self._pl2)
        ctx.save()
        ctx.set_dash([5.0, 5.0])
        ctx.set_source_rgba(rose[0], rose[1], rose[2], 0.78)
        ctx.set_line_width(1.3)
        ctx.move_to(pad_l, y_pl2)
        ctx.line_to(pad_l + plot_w, y_pl2)
        ctx.stroke()
        ctx.restore()
        lbl2 = f"PL2 {self._pl2:g}W"
        ly2 = max(pad_t + 11.0, y_pl2 - 5.0)

        # PL1 dashed line
        y_pl1 = map_w(self._pl1)
        ctx.save()
        ctx.set_dash([4.0, 4.0])
        ctx.set_source_rgba(emerald[0], emerald[1], emerald[2], 0.88)
        ctx.set_line_width(1.4)
        ctx.move_to(pad_l, y_pl1)
        ctx.line_to(pad_l + plot_w, y_pl1)
        ctx.stroke()
        ctx.restore()
        lbl1 = f"PL1 {self._pl1:g}W"
        ly1 = min(pad_t + plot_h - 4.0, y_pl1 + 12.0 if abs(y_pl1 - y_pl2) < 22 else max(pad_t + 11.0, y_pl1 - 5.0))

        # Power area + stroke (amber)
        if self._power:
            n = len(self._power)
            p_pts = [(map_x(i, n), map_w(v)) for i, v in enumerate(self._power)]
            if n >= 2:
                _trace_smooth_curve(ctx, p_pts, pad_t, pad_t + plot_h)
                ctx.line_to(p_pts[-1][0], pad_t + plot_h)
                ctx.line_to(p_pts[0][0], pad_t + plot_h)
                ctx.close_path()
                grad = cairo.LinearGradient(0, pad_t, 0, pad_t + plot_h)
                grad.add_color_stop_rgba(0.0, amber[0], amber[1], amber[2], 0.24)
                grad.add_color_stop_rgba(1.0, amber[0], amber[1], amber[2], 0.0)
                ctx.set_source(grad)
                ctx.fill()

                _trace_smooth_curve(ctx, p_pts, pad_t, pad_t + plot_h)
                ctx.set_source_rgb(*amber)
                ctx.set_line_width(2.1)
                ctx.set_line_join(cairo.LINE_JOIN_ROUND)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.stroke()

            lx, ly = p_pts[-1]
            ctx.set_source_rgba(amber[0], amber[1], amber[2], 0.28)
            ctx.arc(lx, ly, 6.5, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(*amber)
            ctx.arc(lx, ly, 3.4, 0, 2 * math.pi)
            ctx.fill()

        # Frequency stroke (sky)
        if self._freq:
            n = len(self._freq)
            f_pts = [(map_x(i, n), map_f(v)) for i, v in enumerate(self._freq)]
            if n >= 2:
                _trace_smooth_curve(ctx, f_pts, pad_t, pad_t + plot_h)
                ctx.set_source_rgb(*sky)
                ctx.set_line_width(1.9)
                ctx.set_line_join(cairo.LINE_JOIN_ROUND)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.stroke()

            lx, ly = f_pts[-1]
            ctx.set_source_rgba(sky[0], sky[1], sky[2], 0.28)
            ctx.arc(lx, ly, 6.0, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(*sky)
            ctx.arc(lx, ly, 3.2, 0, 2 * math.pi)
            ctx.fill()

        # Draw PL2 and PL1 pill labels on top so they remain razor-readable
        _draw_tag(lbl2, pad_l + 8.0, ly2, rose)
        _draw_tag(lbl1, pad_l + 8.0, ly1, emerald)

        self.set_paintable(_surface_to_texture(surf))


def make_label(text: str, css_classes: Sequence[str] = (), xalign: float = 0.0, wrap: bool = False) -> Gtk.Label:
    lbl = Gtk.Label(label=text)
    lbl.set_xalign(xalign)
    if wrap:
        lbl.set_wrap(True)
    for c in css_classes:
        lbl.add_css_class(c)
    return lbl


def make_dot(css_class: str = "dot-emerald", large: bool = False) -> Gtk.Box:
    dot = Gtk.Box()
    dot.add_css_class("profile-dot-lg" if large else "profile-dot")
    dot.add_css_class(css_class)
    dot.set_valign(Gtk.Align.CENTER)
    dot.set_halign(Gtk.Align.CENTER)
    return dot


def make_status_dot(css_class: str = "status-online") -> Gtk.Box:
    dot = Gtk.Box()
    dot.add_css_class("status-dot")
    dot.add_css_class(css_class)
    dot.set_valign(Gtk.Align.CENTER)
    return dot

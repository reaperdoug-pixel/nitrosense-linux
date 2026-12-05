"""Neon dashboard widgets (ring gauge, history chart, fan curve) and the application CSS.

Futuristic HUD look: near-black navy background, neon cyan primary, hot magenta secondary,
glowing strokes and cyan-to-magenta gradients.
"""

from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .controls import draw_text  # noqa: E402
from .theme import rgba, rounded_rect  # noqa: E402

BG = "#05060f"
CARD = "#0b0f22"
INNER = "#101630"
BORDER = "#1d2a52"
TRACK = "#18213f"
TEXT = "#eaf6ff"
DIM = "#8a9cc4"
ACCENT = "#00e5ff"        # neon cyan
ACCENT_LIGHT = "#7df9ff"  # pale cyan
ACCENT_DEEP = "#062a3d"
MAGENTA = "#ff2bd6"       # hot magenta
VIOLET = "#8b5cff"        # electric violet
LIME = "#39ff88"          # neon green (healthy)
HOT_FRAC = 0.8125  # 85 °C on the 20-100 °C temperature dial
WARN = "#ffb020"
HOT = "#ff3864"

_GLOW_C = "rgba(0, 229, 255, 0.35)"
_GLOW_M = "rgba(255, 43, 214, 0.35)"
_GRAD = f"linear-gradient(120deg, {ACCENT}, {VIOLET} 55%, {MAGENTA})"
_HUD = '"Orbitron", "Rajdhani", "Exo 2", "Inter", sans-serif'

CSS = f"""
window.nitrosense {{
  color: {TEXT};
  background-color: {BG};
  background-image: radial-gradient(circle at 0% 0%, rgba(0, 229, 255, 0.10), transparent 45%),
                    radial-gradient(circle at 100% 100%, rgba(255, 43, 214, 0.10), transparent 45%),
                    radial-gradient(circle at 50% 50%, rgba(139, 92, 255, 0.05), transparent 70%);
}}
.ns-title {{ font-family: {_HUD}; font-weight: 800; font-size: 22px; letter-spacing: 2px;
            color: #ffffff; text-shadow: 0 0 10px {_GLOW_C}; }}
.ns-title-sense {{ color: {MAGENTA}; text-shadow: 0 0 12px {_GLOW_M}; }}
.ns-battery {{ color: {ACCENT_LIGHT}; font-size: 13px; margin-right: 10px; }}
.ns-section {{ font-family: {_HUD}; font-size: 24px; font-weight: 700; letter-spacing: 1px;
              color: #ffffff; text-shadow: 0 0 14px rgba(0, 229, 255, 0.30); }}
.ns-stat {{ font-family: {_HUD}; font-size: 20px; font-weight: 700; color: {ACCENT_LIGHT};
           text-shadow: 0 0 8px rgba(0, 229, 255, 0.35); }}
.ns-side {{ background-image: linear-gradient(180deg, rgba(16, 22, 48, 0.92), rgba(9, 12, 28, 0.92));
           border: 1px solid rgba(0, 229, 255, 0.28); border-radius: 14px; padding: 20px;
           box-shadow: 0 0 24px rgba(0, 229, 255, 0.10), inset 0 1px 0 rgba(125, 249, 255, 0.10); }}
.ns-plan-name {{ font-size: 13px; font-weight: 700; }}
.ns-side-h {{ font-size: 12px; font-weight: 800; color: {ACCENT}; letter-spacing: 2px; }}
.ns-hint {{ color: {DIM}; font-size: 13px; }}
.ns-switches {{ background: rgba(16, 22, 48, 0.7); border: 1px solid {BORDER}; border-radius: 12px; }}
.ns-switches .ns-row {{ padding: 9px 14px; }}
.ns-fan-seg {{ background: rgba(5, 6, 15, 0.7); border: 1px solid {BORDER}; border-radius: 12px;
              padding: 4px; }}
.ns-fan-seg button {{ background: transparent; border: none; box-shadow: none; color: {DIM};
                     border-radius: 8px; padding: 7px 4px; font-size: 13px; font-weight: 700; }}
.ns-fan-seg button:hover {{ color: {ACCENT_LIGHT}; background: rgba(0, 229, 255, 0.06); }}
.ns-fan-seg button:checked {{ background-image: {_GRAD}; color: {BG};
                             box-shadow: 0 0 14px {_GLOW_C}; }}
.ns-plan {{ background: rgba(16, 22, 48, 0.7); border: 1px solid {BORDER}; border-radius: 12px;
           padding: 10px 10px; color: {DIM}; box-shadow: none; }}
.ns-plan:hover {{ border-color: rgba(0, 229, 255, 0.6); color: {TEXT}; }}
.ns-plan:checked {{ background: rgba(0, 229, 255, 0.10); border-color: {ACCENT}; color: {ACCENT_LIGHT};
                   box-shadow: 0 0 16px {_GLOW_C}, inset 0 0 12px rgba(0, 229, 255, 0.12); }}
.ns-plan:checked .ns-dim {{ color: {DIM}; }}
.ns-nav {{ background: rgba(11, 15, 34, 0.8); border: 1px solid {BORDER}; border-radius: 12px;
          padding: 3px; }}
.ns-nav button {{ background: transparent; border: none; box-shadow: none; color: {DIM};
                 padding: 6px 16px; border-radius: 9px; font-size: 14px; font-weight: 600; }}
.ns-nav button:hover {{ background: rgba(0, 229, 255, 0.07); color: {TEXT}; }}
.ns-nav button:checked {{ background-image: linear-gradient(120deg, rgba(0, 229, 255, 0.22),
                                                             rgba(255, 43, 214, 0.22));
                         color: #ffffff; box-shadow: inset 0 -2px 0 {ACCENT}, 0 0 14px rgba(0, 229, 255, 0.20); }}
.ns-win button {{ background: transparent; border: none; box-shadow: none; color: {DIM};
                 padding: 6px; min-width: 0; min-height: 0; border-radius: 8px; }}
.ns-win button:hover {{ background: rgba(255, 43, 214, 0.14); color: #ffffff; }}
.ns-card {{ background-image: linear-gradient(180deg, rgba(16, 22, 48, 0.92), rgba(9, 12, 28, 0.92));
           border: 1px solid rgba(0, 229, 255, 0.22); border-radius: 14px; padding: 16px;
           box-shadow: 0 0 18px rgba(0, 229, 255, 0.07), inset 0 1px 0 rgba(125, 249, 255, 0.08); }}
.ns-h {{ font-size: 13px; color: {ACCENT}; font-weight: 700; letter-spacing: 1px; }}
.ns-big {{ font-family: {_HUD}; font-size: 26px; font-weight: 800; color: #ffffff;
          text-shadow: 0 0 12px {_GLOW_C}; }}
.ns-mid {{ font-family: {_HUD}; font-size: 18px; font-weight: 700; color: #ffffff; }}
.ns-dim {{ color: {DIM}; font-size: 12px; }}
.ns-accent {{ color: {ACCENT}; text-shadow: 0 0 10px {_GLOW_C}; }}
.ns-accent-m {{ color: {MAGENTA}; text-shadow: 0 0 10px {_GLOW_M}; }}
.ns-tile {{ background: rgba(16, 22, 48, 0.75); border: 1px solid {BORDER}; border-radius: 10px;
           padding: 10px 12px; }}
.ns-row {{ padding: 9px 0; border-bottom: 1px solid rgba(29, 42, 82, 0.8); }}
.ns-row:last-child {{ border-bottom: none; }}
.ns-mode {{ background: rgba(16, 22, 48, 0.7); border: 1px solid {BORDER}; border-radius: 14px;
           padding: 16px 18px; color: {DIM}; box-shadow: none; }}
.ns-mode:hover {{ border-color: rgba(0, 229, 255, 0.6); color: {TEXT}; }}
.ns-mode:checked {{ background: rgba(0, 229, 255, 0.10); border-color: {ACCENT}; color: {ACCENT_LIGHT};
                   box-shadow: 0 0 18px {_GLOW_C}, inset 0 0 14px rgba(0, 229, 255, 0.12); }}
.ns-seg {{ background: rgba(16, 22, 48, 0.7); border: 1px solid {BORDER}; border-radius: 9px;
          padding: 5px 14px; color: {DIM}; box-shadow: none; font-size: 13px; font-weight: 600; }}
.ns-seg:hover {{ border-color: rgba(0, 229, 255, 0.6); color: {TEXT}; }}
.ns-seg:checked {{ background-image: {_GRAD}; border-color: transparent; color: {BG};
                  box-shadow: 0 0 12px {_GLOW_C}; }}
.ns-link {{ background: transparent; border: none; box-shadow: none; color: {ACCENT};
           padding: 4px 0; font-size: 13px; }}
.ns-link:hover {{ color: {MAGENTA}; }}
.ns-status {{ color: #ff7a9c; font-size: 12px; }}
switch {{ background: {TRACK}; border: 1px solid {BORDER}; box-shadow: none; border-radius: 14px;
         min-width: 46px; min-height: 26px; }}
switch:checked {{ background-image: linear-gradient(90deg, {ACCENT}, {MAGENTA}); border-color: transparent;
                 box-shadow: 0 0 12px {_GLOW_M}; }}
switch slider {{ background: #ffffff; border: none; box-shadow: 0 0 6px rgba(255, 255, 255, 0.5);
               border-radius: 12px; min-width: 22px; min-height: 22px; margin: 2px; }}
.ns-fan-seg button:disabled, .ns-mode:disabled, .ns-seg:disabled, switch:disabled {{ opacity: 0.35; }}
.ns-mode:checked label {{ color: {ACCENT_LIGHT}; }}
.ns-mode:checked .ns-dim {{ color: {DIM}; }}
scale trough {{ background: {TRACK}; min-height: 6px; border-radius: 3px; border: none; }}
scale trough highlight {{ background-image: linear-gradient(90deg, {ACCENT}, {MAGENTA});
                         border-radius: 3px; border: none; }}
scale trough slider {{ background: #ffffff; min-width: 18px; min-height: 18px; border-radius: 9px;
                     border: 2px solid {ACCENT}; box-shadow: 0 0 10px {_GLOW_C}; margin: -7px; }}
.ns-alert {{ border-radius: 12px; padding: 9px 16px; font-size: 13px; margin: 0 20px 10px 20px; }}
.ns-alert-warn {{ background: rgba(255, 176, 32, 0.12); color: #ffd27a;
                 border: 1px solid rgba(255, 176, 32, 0.55); box-shadow: 0 0 14px rgba(255, 176, 32, 0.15); }}
.ns-alert-crit {{ background: rgba(255, 56, 100, 0.13); color: #ff9db4;
                 border: 1px solid rgba(255, 56, 100, 0.6); box-shadow: 0 0 14px rgba(255, 56, 100, 0.2); }}
.ns-chip {{ border-radius: 12px; padding: 4px 14px; font-size: 12px; font-weight: 800; letter-spacing: 1px; }}
.ns-chip-ok {{ background: rgba(57, 255, 136, 0.12); color: {LIME}; border: 1px solid rgba(57, 255, 136, 0.5);
              box-shadow: 0 0 12px rgba(57, 255, 136, 0.18); }}
.ns-chip-warn {{ background: rgba(255, 176, 32, 0.12); color: {WARN}; border: 1px solid rgba(255, 176, 32, 0.5);
                box-shadow: 0 0 12px rgba(255, 176, 32, 0.18); }}
.ns-chip-crit {{ background: rgba(255, 56, 100, 0.14); color: {HOT}; border: 1px solid rgba(255, 56, 100, 0.55);
                box-shadow: 0 0 12px rgba(255, 56, 100, 0.22); }}
progressbar trough {{ background: {TRACK}; min-height: 8px; border-radius: 4px; border: none; }}
progressbar progress {{ background-image: linear-gradient(90deg, {ACCENT}, {VIOLET}, {MAGENTA});
                       min-height: 8px; border-radius: 4px; border: none; box-shadow: 0 0 8px {_GLOW_C}; }}
progressbar.ns-bar-warn progress {{ background-image: none; background-color: {WARN};
                                    box-shadow: 0 0 8px rgba(255, 176, 32, 0.4); }}
progressbar.ns-bar-crit progress {{ background-image: none; background-color: {HOT};
                                    box-shadow: 0 0 8px rgba(255, 56, 100, 0.45); }}
popover > contents {{ background: {CARD}; border: 1px solid rgba(0, 229, 255, 0.3); border-radius: 14px;
                    color: {TEXT}; box-shadow: 0 0 20px rgba(0, 229, 255, 0.15); }}
"""


def _mix(a: str, b: str, t: float) -> tuple[float, float, float]:
    ra, ga, ba, _ = rgba(a)
    rb, gb, bb, _ = rgba(b)
    return ra + (rb - ra) * t, ga + (gb - ga) * t, ba + (bb - ba) * t


def _glow_stroke(cr, color: str, width: float, glow: float = 1.0) -> None:
    """Stroke the current path as a neon line: two soft halos, then the solid core."""
    r, g, b, _ = rgba(color)
    path = cr.copy_path()
    for mult, alpha in ((4.0, 0.07 * glow), (2.2, 0.16 * glow)):
        cr.new_path()
        cr.append_path(path)
        cr.set_source_rgba(r, g, b, alpha)
        cr.set_line_width(width * mult)
        cr.stroke()
    cr.new_path()
    cr.append_path(path)
    cr.set_source_rgba(r, g, b, 1)
    cr.set_line_width(width)
    cr.stroke()


def _panel(cr, w, h) -> None:
    """Chart background: dark glass with a faint cyan frame and corner brackets."""
    rounded_rect(cr, 0.5, 0.5, w - 1, h - 1, 10)
    grad = cairo.LinearGradient(0, 0, 0, h)
    grad.add_color_stop_rgba(0, *rgba(INNER)[:3], 0.95)
    grad.add_color_stop_rgba(1, *rgba(BG)[:3], 0.95)
    cr.set_source(grad)
    cr.fill_preserve()
    cr.set_source_rgba(*rgba(ACCENT)[:3], 0.22)
    cr.set_line_width(1)
    cr.stroke()
    cr.set_source_rgba(*rgba(ACCENT)[:3], 0.8)
    cr.set_line_width(1.5)
    L = 10
    for x, y, dx, dy in ((3, 3, 1, 1), (w - 3, 3, -1, 1), (3, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
        cr.move_to(x, y + dy * L)
        cr.line_to(x, y)
        cr.line_to(x + dx * L, y)
    cr.stroke()


def _grid(cr, x0, x1, y) -> None:
    cr.set_source_rgba(*rgba(ACCENT)[:3], 0.08)
    cr.set_line_width(1)
    cr.set_dash([2, 4])
    cr.move_to(x0, y)
    cr.line_to(x1, y)
    cr.stroke()
    cr.set_dash([])


def _area(cr, color: str, top: float, bottom: float, alpha: float) -> None:
    """Fill the current path with a vertical fade of `color`."""
    r, g, b, _ = rgba(color)
    grad = cairo.LinearGradient(0, top, 0, bottom)
    grad.add_color_stop_rgba(0, r, g, b, alpha)
    grad.add_color_stop_rgba(1, r, g, b, 0.0)
    cr.set_source(grad)
    cr.fill()


class Gauge(Gtk.DrawingArea):
    """270-degree HUD ring: a value 0..1, a big centre text and a small caption under it.

    The arc fades from `color` to `color2` along the dial and turns amber/red past `hot`.
    """

    def __init__(self, size: int = 150, color: str = ACCENT, title: str = "",
                 hot: float = 0.9, color2: str | None = None) -> None:
        super().__init__()
        self.size, self.color, self.color2 = size, color, color2 or VIOLET
        self.title, self.hot = title, hot
        self.frac = 0.0
        self.text = "--"
        self.sub = ""
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_halign(Gtk.Align.CENTER)
        self.set_draw_func(lambda _a, cr, w, h: self._draw(cr, w, h))

    def set_value(self, frac: float | None, text: str, sub: str = "") -> None:
        self.frac = 0.0 if frac is None else max(0.0, min(1.0, frac))
        self.text, self.sub = text, sub
        self.queue_draw()

    def _draw(self, cr, w, h) -> None:
        cx, cy = w / 2, h / 2
        width = max(7.0, self.size * 0.06)
        r = min(w, h) / 2 - width * 2.2
        start, sweep = 0.75 * math.pi, 1.5 * math.pi
        hot = self.frac >= self.hot
        c1, c2 = (WARN, HOT) if hot else (self.color, self.color2)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)

        # faint inner ring and the dim track
        cr.set_source_rgba(*rgba(ACCENT)[:3], 0.10)
        cr.set_line_width(1)
        cr.arc(cx, cy, r - width * 1.4, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgba(*rgba(TRACK))
        cr.set_line_width(width)
        cr.arc(cx, cy, r, start, start + sweep)
        cr.stroke()

        # HUD ticks around the dial; the ones under the value light up
        ticks = 48
        outer = r + width * 1.15
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        for i in range(ticks + 1):
            t = i / ticks
            a = start + sweep * t
            major = i % 6 == 0
            ln = width * (0.9 if major else 0.5)
            lit = t <= self.frac and self.frac > 0.005
            if lit:
                cr.set_source_rgba(*_mix(c1, c2, t), 0.95)
            else:
                cr.set_source_rgba(*rgba(DIM)[:3], 0.35 if major else 0.18)
            cr.set_line_width(2 if major else 1.2)
            cr.move_to(cx + math.cos(a) * outer, cy + math.sin(a) * outer)
            cr.line_to(cx + math.cos(a) * (outer + ln), cy + math.sin(a) * (outer + ln))
            cr.stroke()

        if self.frac > 0.005:
            end = start + sweep * self.frac
            # glow halo under the arc
            for mult, alpha in ((3.2, 0.06), (2.0, 0.12)):
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                cr.set_line_width(width * mult)
                grad_steps = max(2, int(60 * self.frac))
                for k in range(grad_steps):
                    a0 = start + sweep * self.frac * k / grad_steps
                    a1 = start + sweep * self.frac * (k + 1) / grad_steps
                    cr.set_source_rgba(*_mix(c1, c2, (a0 - start) / sweep), alpha)
                    cr.arc(cx, cy, r, a0, a1)
                    cr.stroke()
            # solid gradient arc, drawn as short segments so the colour follows the dial
            steps = max(2, int(120 * self.frac))
            cr.set_line_width(width)
            cr.set_line_cap(cairo.LINE_CAP_BUTT)
            for k in range(steps):
                a0 = start + sweep * self.frac * k / steps
                a1 = start + sweep * self.frac * (k + 1) / steps + 0.004
                cr.set_source_rgba(*_mix(c1, c2, (a0 - start) / sweep), 1)
                cr.arc(cx, cy, r, a0, min(a1, end))
                cr.stroke()
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgba(*_mix(c1, c2, 0), 1)
            cr.arc(cx, cy, r, start, start + 0.001)
            cr.stroke()
            # bright tip
            tip = _mix(c1, c2, self.frac)
            tx, ty = cx + math.cos(end) * r, cy + math.sin(end) * r
            cr.set_source_rgba(*tip, 0.35)
            cr.arc(tx, ty, width * 0.95, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.arc(tx, ty, width * 0.32, 0, 2 * math.pi)
            cr.fill()

        if self.title:
            draw_text(cr, self.title, cx, cy - self.size * 0.30, self.size * 0.075,
                      c1, bold=True, align="center")
        draw_text(cr, self.text, cx, cy - self.size * 0.14, self.size * 0.19,
                  HOT if hot else "#ffffff", bold=True, align="center")
        if self.sub:
            draw_text(cr, self.sub, cx, cy + self.size * 0.09, self.size * 0.072, DIM,
                      align="center")


class History(Gtk.DrawingArea):
    """Temperature (cyan line) and load (magenta area) over the last 12 minutes (1 sample/s)."""

    SAMPLES = 720

    def __init__(self, height: int = 130) -> None:
        super().__init__()
        self.set_content_height(height)
        self.set_hexpand(True)
        self.temp: list[float | None] = [None] * self.SAMPLES
        self.load: list[float | None] = [None] * self.SAMPLES
        self.note: str | None = None
        self.set_draw_func(lambda _a, cr, w, h: self._draw(cr, w, h))

    def push(self, temp: float | None, load: float | None) -> None:
        self.temp = self.temp[1:] + [temp]
        self.load = self.load[1:] + [load]
        self.queue_draw()

    def temps(self) -> list[float]:
        return [v for v in self.temp if v is not None]

    def _series(self, cr, data, w, h, color, fill_alpha, line) -> None:
        step = w / (self.SAMPLES - 1)
        pts = [(i * step, h - 2 - max(0.0, min(100.0, v)) / 100 * (h - 4))
               for i, v in enumerate(data) if v is not None]
        if len(pts) < 2:
            return
        if fill_alpha:
            cr.move_to(pts[0][0], h - 1)
            for x, y in pts:
                cr.line_to(x, y)
            cr.line_to(pts[-1][0], h - 1)
            cr.close_path()
            _area(cr, color, 0, h, fill_alpha * 2)
        if line:
            cr.move_to(*pts[0])
            for x, y in pts[1:]:
                cr.line_to(x, y)
            _glow_stroke(cr, color, 1.7)

    def _draw(self, cr, w, h) -> None:
        _panel(cr, w, h)
        cr.save()
        rounded_rect(cr, 0.5, 0.5, w - 1, h - 1, 10)
        cr.clip()
        for frac in (0.25, 0.5, 0.75):
            _grid(cr, 0, w, round(h * frac) + 0.5)
        self._series(cr, self.load, w, h, MAGENTA, 0.18, False)
        self._series(cr, self.temp, w, h, ACCENT, 0.0, True)
        cr.restore()
        if self.note:
            draw_text(cr, self.note, w / 2, h / 2 - 8, 13, DIM, align="center")


class TimeChart(Gtk.DrawingArea):
    """Long-range chart: average line, faint peak line, optional load area, time axis.

    Values are plain numbers; `fmt` turns an axis value into text (unit conversion).
    Gaps (suspend, service stopped) break the line instead of being interpolated.
    """

    LEFT, BOTTOM = 44, 18

    def __init__(self, height: int = 130, fmt=lambda v: f"{v:.0f}", suffix: str = "°",
                 mode: str = "temp") -> None:
        """mode: "temp" auto-scales, "zero" auto-scales from 0, "percent" is fixed 0-100."""
        super().__init__()
        self.suffix, self.mode = suffix, mode
        self.set_content_height(height)
        self.set_hexpand(True)
        self.fmt = fmt
        self.points: list[dict] = []
        self.key = ""
        self.since = self.until = 0.0
        self.step = 60.0
        self.load = False
        self.flag: str | None = None
        self.note: str | None = "Sem dados ainda"
        self.set_draw_func(lambda _a, cr, w, h: self._draw(cr, w, h))

    def set_data(self, points, key: str, since: float, until: float, step: float,
                 load: bool = False, flag: str | None = None) -> None:
        """flag: a series (0-100 %) whose non-zero buckets are shaded red, e.g. throttling."""
        self.points, self.key = points or [], key
        self.since, self.until, self.step, self.load, self.flag = since, until, step, load, flag
        self.note = None if any(key in p for p in self.points) else "Sem dados neste período"
        self.queue_draw()

    @staticmethod
    def _clock(t: float, span: float) -> str:
        import time
        return time.strftime("%H:%M" if span <= 86400 else "%d/%m %Hh", time.localtime(t))

    def _draw(self, cr, w, h) -> None:
        _panel(cr, w, h)
        x0, x1, y0, y1 = self.LEFT, w - 10, 8, h - self.BOTTOM
        span = max(1.0, self.until - self.since)
        vals = [p[self.key] for p in self.points if self.key in p]
        vals += [p[self.key + "_max"] for p in self.points if self.key + "_max" in p]
        if not vals:
            if self.note:
                draw_text(cr, self.note, w / 2, h / 2 - 8, 13, DIM, align="center")
            return
        if self.mode == "percent":
            lo, hi, ticks = 0.0, 100.0, 5
        elif self.mode == "nice0":  # from 0, three even steps of 1 / 2 / 2.5 / 5 x 10^n
            lo, ticks = 0.0, 4
            top, unit = max(vals) * 1.05, 0.1
            while True:
                size = next((m * unit for m in (1, 2, 2.5, 5) if m * unit * 3 >= top), None)
                if size:
                    break
                unit *= 10
            hi = size * 3
        else:
            lo = 0.0 if self.mode == "zero" else max(0.0, math.floor((min(vals) - 5) / 10) * 10)
            hi = lo + max(1, math.ceil((max(vals) + 5 - lo) / 30)) * 30  # ticks on multiples of 10
            ticks = 4

        def px(t): return x0 + (t - self.since) / span * (x1 - x0)
        def py(v): return y1 - (v - lo) / (hi - lo) * (y1 - y0)

        cr.set_line_width(1)
        for i in range(ticks):
            v = lo + (hi - lo) * i / (ticks - 1)
            y = round(py(v)) + 0.5
            _grid(cr, x0, x1, y)
            draw_text(cr, self.fmt(v) + self.suffix, x0 - 6, y - 7, 10.5, DIM, align="right")
        for frac, align in ((0, "left"), (0.5, "center"), (1, "right")):
            draw_text(cr, self._clock(self.since + span * frac, span), x0 + (x1 - x0) * frac,
                      h - 15, 10.5, DIM, align=align)

        def runs(key):
            run, last = [], None
            for p in self.points:
                if key not in p:
                    continue
                if last is not None and p["t"] - last > self.step * 3:
                    yield run
                    run = []
                run.append((px(p["t"]), p[key]))
                last = p["t"]
            if run:
                yield run

        cr.save()
        cr.rectangle(x0, 0, x1 - x0, h)
        cr.clip()
        if self.flag:  # shade the buckets where the flag series is above zero
            r, g, b, _ = rgba(HOT)
            bar = max(2.0, self.step / span * (x1 - x0))
            for p in self.points:
                v = p.get(self.flag)
                if v:
                    cr.rectangle(px(p["t"]), y0, bar, y1 - y0)
                    cr.set_source_rgba(r, g, b, 0.18 + 0.30 * min(1.0, v / 100))
                    cr.fill()
        if self.load:  # CPU load 0-100 % as a magenta area behind the temperature
            for run in runs("load"):
                cr.move_to(run[0][0], y1)
                for x, v in run:
                    cr.line_to(x, y1 - v / 100 * (y1 - y0))
                cr.line_to(run[-1][0], y1)
                cr.close_path()
                _area(cr, MAGENTA, y0, y1, 0.30)
        r, g, b, _ = rgba(VIOLET)
        for run in runs(self.key + "_max"):
            cr.move_to(run[0][0], py(run[0][1]))
            for x, v in run[1:]:
                cr.line_to(x, py(v))
            cr.set_source_rgba(r, g, b, 0.7)
            cr.set_line_width(1)
            cr.stroke()
        r, g, b, _ = rgba(ACCENT)
        for run in runs(self.key):
            if len(run) == 1:
                cr.arc(run[0][0], py(run[0][1]), 2.2, 0, 2 * math.pi)
                cr.set_source_rgba(r, g, b, 1)
                cr.fill()
                continue
            cr.move_to(run[0][0], py(run[0][1]))
            for x, v in run[1:]:
                cr.line_to(x, py(v))
            cr.line_to(run[-1][0], y1)
            cr.line_to(run[0][0], y1)
            cr.close_path()
            _area(cr, ACCENT, y0, y1, 0.22)
            cr.move_to(run[0][0], py(run[0][1]))
            for x, v in run[1:]:
                cr.line_to(x, py(v))
            _glow_stroke(cr, ACCENT, 1.8)
        cr.restore()


class FanCurveEditor(Gtk.DrawingArea):
    """Fan speed (%) against temperature: drag the points up or down.

    The temperatures are fixed, only the speeds move; each point stays between its
    neighbours, never drops below `floor` and the last point is locked at 100 %.
    """

    LEFT, RIGHT, TOP, BOTTOM = 46, 16, 14, 24
    T_MIN, T_MAX = 30, 100
    SNAP = 5

    def __init__(self, height: int = 230, floor: int = 20, safety: int = 88,
                 fmt=lambda v: f"{v:.0f}", on_change=None) -> None:
        super().__init__()
        self.set_content_height(height)
        self.set_hexpand(True)
        self.floor, self.safety, self.fmt, self.on_change = floor, safety, fmt, on_change
        self.points: list[list[int]] = []
        self.live: tuple[float | None, int | None] = (None, None)
        self.dragging: int | None = None
        self._start_y = 0.0
        self.set_draw_func(lambda _a, cr, w, h: self._draw(cr, w, h))
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._begin)
        drag.connect("drag-update", self._update)
        drag.connect("drag-end", self._end)
        self.add_controller(drag)

    # ----------------------------------------------------------- data
    def set_points(self, points) -> None:
        if self.dragging is None:
            self.points = [list(p) for p in points]
            self.queue_draw()

    def set_live(self, temp, percent) -> None:
        self.live = (temp, percent)
        self.queue_draw()

    # -------------------------------------------------------- geometry
    def _box(self):
        w, h = self.get_width(), self.get_height()
        return self.LEFT, w - self.RIGHT, self.TOP, h - self.BOTTOM

    def _px(self, t: float) -> float:
        x0, x1, _y0, _y1 = self._box()
        return x0 + (t - self.T_MIN) / (self.T_MAX - self.T_MIN) * (x1 - x0)

    def _py(self, pct: float) -> float:
        _x0, _x1, y0, y1 = self._box()
        return y1 - pct / 100 * (y1 - y0)

    def _pct_at(self, y: float) -> float:
        _x0, _x1, y0, y1 = self._box()
        return (y1 - y) / (y1 - y0) * 100

    # ------------------------------------------------------ interaction
    def _begin(self, _g, x: float, y: float) -> None:
        best, best_d = None, 22.0
        for i, (t, p) in enumerate(self.points[:-1]):  # the last point is locked
            d = math.hypot(self._px(t) - x, self._py(p) - y)
            if d < best_d:
                best, best_d = i, d
        self.dragging = best
        self._start_y = y
        self._start_pct = self.points[best][1] if best is not None else 0

    def _update(self, _g, _dx: float, dy: float) -> None:
        i = self.dragging
        if i is None:
            return
        pct = self._start_pct - dy / (self._box()[3] - self._box()[2]) * 100
        lo = max(self.floor, self.points[i - 1][1] if i > 0 else self.floor)
        hi = self.points[i + 1][1]
        pct = round(pct / self.SNAP) * self.SNAP
        self.points[i][1] = int(max(lo, min(hi, pct)))
        self.queue_draw()

    def _end(self, _g, _dx: float, _dy: float) -> None:
        moved = self.dragging is not None
        self.dragging = None
        if moved and self.on_change:
            self.on_change([list(p) for p in self.points])
        self.queue_draw()

    # ---------------------------------------------------------- drawing
    def _draw(self, cr, w, h) -> None:
        _panel(cr, w, h)
        x0, x1, y0, y1 = self._box()
        # danger zone: the service forces 100 % here whatever the curve says
        r, g, b, _ = rgba(HOT)
        cr.rectangle(self._px(self.safety), y0, x1 - self._px(self.safety), y1 - y0)
        cr.set_source_rgba(r, g, b, 0.13)
        cr.fill()
        draw_text(cr, "100% automático", x1 - 6, y1 - 17, 10.5, HOT, align="right")
        cr.set_line_width(1)
        for pct in (0, 25, 50, 75, 100):
            y = round(self._py(pct)) + 0.5
            _grid(cr, x0, x1, y)
            draw_text(cr, f"{pct}%", x0 - 6, y - 7, 10.5, DIM, align="right")
        for t in (40, 50, 60, 70, 80, 90, 100):
            draw_text(cr, self.fmt(t) + "°", self._px(t), h - 17, 10.5, DIM, align="center")
        if not self.points:
            return
        cr.save()
        cr.rectangle(x0, y0 - 4, x1 - x0, y1 - y0 + 8)
        cr.clip()
        def curve():
            cr.move_to(self._px(self.T_MIN), self._py(self.points[0][1]))
            for t, p in self.points:
                cr.line_to(self._px(t), self._py(p))
            cr.line_to(self._px(self.T_MAX), self._py(self.points[-1][1]))
        curve()
        cr.line_to(self._px(self.T_MAX), y1)
        cr.line_to(self._px(self.T_MIN), y1)
        cr.close_path()
        _area(cr, VIOLET, y0, y1, 0.30)
        # line coloured cyan -> magenta from cool to hot
        grad = cairo.LinearGradient(x0, 0, x1, 0)
        grad.add_color_stop_rgb(0, *rgba(ACCENT)[:3])
        grad.add_color_stop_rgb(0.6, *rgba(VIOLET)[:3])
        grad.add_color_stop_rgb(1, *rgba(MAGENTA)[:3])
        for width, alpha in ((9, 0.08), (5, 0.18)):
            curve()
            cr.push_group()
            cr.set_source(grad)
            cr.set_line_width(width)
            cr.stroke()
            cr.pop_group_to_source()
            cr.paint_with_alpha(alpha)
        curve()
        cr.set_source(grad)
        cr.set_line_width(2.4)
        cr.stroke()
        cr.restore()
        temp, pct = self.live
        if temp is not None and self.T_MIN <= temp <= self.T_MAX:
            x = self._px(temp)
            cr.set_source_rgba(*rgba(ACCENT_LIGHT))
            cr.set_line_width(1)
            cr.set_dash([4, 4])
            cr.move_to(x, y0)
            cr.line_to(x, y1)
            cr.stroke()
            cr.set_dash([])
            if pct is not None:
                cr.arc(x, self._py(pct), 4.5, 0, 2 * math.pi)
                cr.fill()
        for i, (t, p) in enumerate(self.points):
            cx, cy = self._px(t), self._py(p)
            locked = i == len(self.points) - 1
            color = TRACK if locked else _mix(ACCENT, MAGENTA, (t - self.T_MIN) / (self.T_MAX - self.T_MIN))
            if not locked:
                cr.arc(cx, cy, 13 if self.dragging == i else 10, 0, 2 * math.pi)
                cr.set_source_rgba(*color, 0.18)
                cr.fill()
            cr.arc(cx, cy, 8 if self.dragging == i else 6, 0, 2 * math.pi)
            cr.set_source_rgba(*(rgba(TRACK) if locked else (*color, 1)))
            cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.set_line_width(1.5)
            cr.stroke()
            if self.dragging == i:
                draw_text(cr, f"{p}%", cx, cy - 26, 12, "#ffffff", bold=True, align="center")

"""Dashboard widgets (ring gauge, history chart, fan curve) and the application CSS.

Instrument-panel look: flat graphite surfaces, one "volt" chartreuse accent for what is
active or selected, and amber/red kept for heat and warnings only, so a colour always means
something. Numbers use tabular figures so live values do not jitter.
"""

from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .controls import draw_text as _draw_text  # noqa: E402
from .theme import rgba, rounded_rect  # noqa: E402

# graphite neutrals
BG = "#0e0f11"
CARD = "#15161a"
INNER = "#1b1c21"
BORDER = "#25272d"
TRACK = "#24262c"
TEXT = "#ececea"
DIM = "#8b8e96"
FAINT = "#5d6068"
# the one accent
ACCENT = "#c6f135"        # volt
ACCENT_LIGHT = "#dcf77f"
ACCENT_DEEP = "#262d10"
ON_ACCENT = "#11140a"     # text on an accent fill
# signals
OK = ACCENT
WARN = "#f5a524"
HOT = "#f2545b"
HOT_FRAC = 0.8125  # 85 °C on the 20-100 °C temperature dial

FONT = "Geist, Inter, Cantarell, Noto Sans, sans-serif"
_FONT_CSS = '"Geist", "Inter", "Cantarell", "Noto Sans", sans-serif'
_A = "198, 241, 53"  # ACCENT as r, g, b for rgba()


def draw_text(cr, text, x, y, size, color, bold=False, align="left", **kw):
    return _draw_text(cr, text, x, y, size, color, bold=bold, align=align, family=FONT, **kw)


CSS = f"""
window.nitrosense {{
  color: {TEXT};
  background-color: {BG};
  font-family: {_FONT_CSS};
  font-feature-settings: "tnum";
}}
.ns-title {{ font-weight: 700; font-size: 18px; letter-spacing: -0.2px; color: {TEXT}; }}
.ns-title-sense {{ color: {DIM}; font-weight: 500; }}
.ns-battery {{ color: {DIM}; font-size: 12px; font-weight: 500; margin-right: 10px; }}
.ns-section {{ font-size: 22px; font-weight: 650; letter-spacing: -0.4px; color: {TEXT}; }}
.ns-stats {{ border-top: 1px solid {BORDER}; padding-top: 14px; }}
.ns-stat {{ font-size: 20px; font-weight: 600; letter-spacing: -0.3px; color: {TEXT}; }}
.ns-side {{ background-color: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; padding: 20px; }}
.ns-plan-name {{ font-size: 13px; font-weight: 600; }}
.ns-side-h {{ font-size: 12px; font-weight: 600; color: {DIM}; letter-spacing: 0.2px; }}
.ns-hint {{ color: {DIM}; font-size: 12px; }}
.ns-switches {{ background-color: {INNER}; border: 1px solid {BORDER}; border-radius: 10px; }}
.ns-switches .ns-row {{ padding: 9px 14px; }}
.ns-fan-seg {{ background-color: {BG}; border: 1px solid {BORDER}; border-radius: 10px; padding: 3px; }}
.ns-fan-seg button {{ background: transparent; border: none; box-shadow: none; color: {DIM};
                     border-radius: 7px; padding: 7px 4px; font-size: 13px; font-weight: 600; }}
.ns-fan-seg button:hover {{ color: {TEXT}; background-color: {INNER}; }}
.ns-fan-seg button:checked {{ background-color: {ACCENT}; color: {ON_ACCENT}; }}
.ns-plan {{ background-color: {INNER}; border: 1px solid {BORDER}; border-radius: 10px;
           padding: 10px 8px; color: {TEXT}; box-shadow: none; }}
.ns-plan:hover {{ border-color: {FAINT}; }}
.ns-plan:checked {{ background-color: rgba({_A}, 0.08); border-color: {ACCENT}; color: {ACCENT}; }}
.ns-plan:checked .ns-dim {{ color: {DIM}; }}
.ns-nav {{ padding: 0; }}
.ns-nav button {{ background: transparent; border: none; box-shadow: none; color: {DIM};
                 padding: 7px 13px; border-radius: 8px; font-size: 13px; font-weight: 500; }}
.ns-nav button:hover {{ color: {TEXT}; background-color: {CARD}; }}
.ns-nav button:checked {{ color: {TEXT}; background-color: {INNER};
                         box-shadow: inset 0 0 0 1px {BORDER}, inset 0 -2px 0 {ACCENT}; }}
.ns-win button {{ background: transparent; border: none; box-shadow: none; color: {DIM};
                 padding: 6px; min-width: 0; min-height: 0; border-radius: 8px; }}
.ns-win button:hover {{ background-color: {INNER}; color: {TEXT}; }}
.ns-card {{ background-color: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; padding: 18px; }}
.ns-h {{ font-size: 12px; color: {DIM}; font-weight: 600; letter-spacing: 0.2px; }}
.ns-big {{ font-size: 26px; font-weight: 700; letter-spacing: -0.5px; color: {TEXT}; }}
.ns-mid {{ font-size: 17px; font-weight: 600; letter-spacing: -0.2px; color: {TEXT}; }}
.ns-dim {{ color: {DIM}; font-size: 12px; }}
.ns-accent {{ color: {ACCENT}; }}
.ns-accent-m {{ color: {ACCENT}; }}
.ns-tile {{ background-color: {INNER}; border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 12px; }}
.ns-row {{ padding: 10px 0; border-bottom: 1px solid {BORDER}; }}
.ns-row:last-child {{ border-bottom: none; }}
.ns-mode {{ background-color: {INNER}; border: 1px solid {BORDER}; border-radius: 12px;
           padding: 16px 18px; color: {TEXT}; box-shadow: none; }}
.ns-mode:hover {{ border-color: {FAINT}; }}
.ns-mode:checked {{ background-color: rgba({_A}, 0.08); border-color: {ACCENT}; }}
.ns-mode:checked label {{ color: {ACCENT}; }}
.ns-mode:checked .ns-dim {{ color: {DIM}; }}
.ns-seg {{ background-color: {INNER}; border: 1px solid {BORDER}; border-radius: 8px;
          padding: 5px 14px; color: {DIM}; box-shadow: none; font-size: 12px; font-weight: 600; }}
.ns-seg:hover {{ border-color: {FAINT}; color: {TEXT}; }}
.ns-seg:checked {{ background-color: {ACCENT}; border-color: {ACCENT}; color: {ON_ACCENT}; }}
.ns-link {{ background: transparent; border: none; box-shadow: none; color: {ACCENT};
           padding: 4px 0; font-size: 13px; }}
.ns-link:hover {{ color: {ACCENT_LIGHT}; }}
.ns-status {{ color: {HOT}; font-size: 12px; }}
switch {{ background-color: {TRACK}; border: 1px solid {BORDER}; box-shadow: none; border-radius: 14px;
         min-width: 44px; min-height: 24px; }}
switch:checked {{ background-color: {ACCENT}; border-color: {ACCENT}; }}
switch slider {{ background-color: #c9cbd0; border: none; box-shadow: none;
               border-radius: 11px; min-width: 20px; min-height: 20px; margin: 2px; }}
switch:checked slider {{ background-color: {ON_ACCENT}; }}
.ns-fan-seg button:disabled, .ns-mode:disabled, .ns-seg:disabled, .ns-plan:disabled,
switch:disabled {{ opacity: 0.35; }}
scale trough {{ background-color: {TRACK}; min-height: 4px; border-radius: 2px; border: none; }}
scale trough highlight {{ background-color: {ACCENT}; border-radius: 2px; border: none; }}
scale trough slider {{ background-color: {TEXT}; min-width: 16px; min-height: 16px; border-radius: 8px;
                     border: 3px solid {BG}; box-shadow: 0 0 0 1px {ACCENT}; margin: -8px; }}
.ns-alert {{ border-radius: 10px; padding: 9px 16px; font-size: 13px; margin: 0 20px 10px 20px; }}
.ns-alert-warn {{ background-color: rgba(245, 165, 36, 0.10); color: #f8c062;
                 border: 1px solid rgba(245, 165, 36, 0.45); }}
.ns-alert-crit {{ background-color: rgba(242, 84, 91, 0.10); color: #f7898e;
                 border: 1px solid rgba(242, 84, 91, 0.5); }}
.ns-chip {{ border-radius: 999px; padding: 3px 12px; font-size: 12px; font-weight: 600; }}
.ns-chip-ok {{ background-color: rgba({_A}, 0.10); color: {ACCENT}; border: 1px solid rgba({_A}, 0.35); }}
.ns-chip-warn {{ background-color: rgba(245, 165, 36, 0.10); color: {WARN};
                border: 1px solid rgba(245, 165, 36, 0.40); }}
.ns-chip-crit {{ background-color: rgba(242, 84, 91, 0.12); color: {HOT};
                border: 1px solid rgba(242, 84, 91, 0.45); }}
progressbar trough {{ background-color: {TRACK}; min-height: 6px; border-radius: 3px; border: none; }}
progressbar progress {{ background-color: {ACCENT}; min-height: 6px; border-radius: 3px; border: none; }}
progressbar.ns-bar-warn progress {{ background-color: {WARN}; }}
progressbar.ns-bar-crit progress {{ background-color: {HOT}; }}
popover > contents {{ background-color: {CARD}; border: 1px solid {BORDER}; border-radius: 12px;
                    color: {TEXT}; }}
tooltip {{ background-color: {INNER}; border: 1px solid {BORDER}; color: {TEXT}; border-radius: 8px; }}
"""


def _mix(a: str, b: str, t: float) -> tuple[float, float, float]:
    ra, ga, ba, _ = rgba(a)
    rb, gb, bb, _ = rgba(b)
    return ra + (rb - ra) * t, ga + (gb - ga) * t, ba + (bb - ba) * t


def _line(cr, color: str, width: float, alpha: float = 1.0) -> None:
    """Stroke the current path as a plain, crisp line."""
    cr.set_source_rgba(*rgba(color)[:3], alpha)
    cr.set_line_width(width)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.stroke()


def _panel(cr, w, h) -> None:
    """Chart background: a slightly recessed graphite well."""
    rounded_rect(cr, 0.5, 0.5, w - 1, h - 1, 10)
    cr.set_source_rgba(*rgba(BG)[:3], 1)
    cr.fill_preserve()
    cr.set_source_rgba(*rgba(BORDER)[:3], 1)
    cr.set_line_width(1)
    cr.stroke()


def _grid(cr, x0, x1, y) -> None:
    cr.set_source_rgba(*rgba(TEXT)[:3], 0.06)
    cr.set_line_width(1)
    cr.move_to(x0, y)
    cr.line_to(x1, y)
    cr.stroke()


def _area(cr, color: str, top: float, bottom: float, alpha: float) -> None:
    """Fill the current path with a vertical fade of `color`."""
    r, g, b, _ = rgba(color)
    grad = cairo.LinearGradient(0, top, 0, bottom)
    grad.add_color_stop_rgba(0, r, g, b, alpha)
    grad.add_color_stop_rgba(1, r, g, b, alpha * 0.15)
    cr.set_source(grad)
    cr.fill()


class Gauge(Gtk.DrawingArea):
    """270-degree instrument ring: a value 0..1, a big centre text and a small caption under it.

    The arc is `color` (fading to `color2` when given) and turns amber/red past `hot`.
    """

    def __init__(self, size: int = 150, color: str = ACCENT, title: str = "",
                 hot: float = 0.9, color2: str | None = None) -> None:
        super().__init__()
        self.size, self.color, self.color2 = size, color, color2 or color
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
        width = max(6.0, self.size * 0.05)
        r = min(w, h) / 2 - width * 2.4
        start, sweep = 0.75 * math.pi, 1.5 * math.pi
        hot = self.frac >= self.hot
        c1, c2 = (WARN, HOT) if hot else (self.color, self.color2)

        # scale marks outside the ring: majors every 10 %, the ones under the value lit
        ticks = 40
        outer = r + width * 1.3
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        for i in range(ticks + 1):
            t = i / ticks
            a = start + sweep * t
            major = i % 4 == 0
            ln = width * (0.95 if major else 0.45)
            lit = t <= self.frac and self.frac > 0.005
            if lit:
                cr.set_source_rgba(*_mix(c1, c2, t), 0.9)
            else:
                cr.set_source_rgba(*rgba(FAINT)[:3], 0.7 if major else 0.35)
            cr.set_line_width(1.6 if major else 1)
            cr.move_to(cx + math.cos(a) * outer, cy + math.sin(a) * outer)
            cr.line_to(cx + math.cos(a) * (outer + ln), cy + math.sin(a) * (outer + ln))
            cr.stroke()

        # track
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(*rgba(TRACK))
        cr.set_line_width(width)
        cr.arc(cx, cy, r, start, start + sweep)
        cr.stroke()

        if self.frac > 0.005:
            end = start + sweep * self.frac
            if c1 == c2:
                cr.set_source_rgba(*rgba(c1))
                cr.arc(cx, cy, r, start, end)
                cr.stroke()
            else:  # short segments so the colour follows the dial
                steps = max(2, int(120 * self.frac))
                cr.set_line_cap(cairo.LINE_CAP_BUTT)
                for k in range(steps):
                    a0 = start + sweep * self.frac * k / steps
                    a1 = start + sweep * self.frac * (k + 1) / steps + 0.004
                    cr.set_source_rgba(*_mix(c1, c2, (a0 - start) / sweep), 1)
                    cr.arc(cx, cy, r, a0, min(a1, end))
                    cr.stroke()
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                for a, col in ((start, _mix(c1, c2, 0)), (end, _mix(c1, c2, self.frac))):
                    cr.set_source_rgba(*col, 1)
                    cr.arc(cx, cy, r, a, a + 0.001)
                    cr.stroke()
            # needle dot at the tip, cut out of the arc
            tx, ty = cx + math.cos(end) * r, cy + math.sin(end) * r
            cr.set_source_rgba(*rgba(BG))
            cr.arc(tx, ty, width * 0.62, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgba(*rgba(TEXT))
            cr.arc(tx, ty, width * 0.3, 0, 2 * math.pi)
            cr.fill()

        if self.title:
            draw_text(cr, self.title, cx, cy - self.size * 0.29, self.size * 0.062,
                      DIM, bold=True, align="center")
        draw_text(cr, self.text, cx, cy - self.size * 0.15, self.size * 0.20,
                  HOT if hot else TEXT, bold=True, align="center")
        if self.sub:
            draw_text(cr, self.sub, cx, cy + self.size * 0.10, self.size * 0.062, DIM,
                      align="center")


class History(Gtk.DrawingArea):
    """Temperature (accent line) and load (grey area) over the last 12 minutes (1 sample/s)."""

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
            _line(cr, color, 1.8)

    def _draw(self, cr, w, h) -> None:
        _panel(cr, w, h)
        cr.save()
        rounded_rect(cr, 0.5, 0.5, w - 1, h - 1, 10)
        cr.clip()
        for frac in (0.25, 0.5, 0.75):
            _grid(cr, 0, w, round(h * frac) + 0.5)
        self._series(cr, self.load, w, h, DIM, 0.09, False)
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
        if self.load:  # CPU load 0-100 % as a grey area behind the temperature
            for run in runs("load"):
                cr.move_to(run[0][0], y1)
                for x, v in run:
                    cr.line_to(x, y1 - v / 100 * (y1 - y0))
                cr.line_to(run[-1][0], y1)
                cr.close_path()
                _area(cr, DIM, y0, y1, 0.20)
        r, g, b, _ = rgba(TEXT)
        for run in runs(self.key + "_max"):
            cr.move_to(run[0][0], py(run[0][1]))
            for x, v in run[1:]:
                cr.line_to(x, py(v))
            cr.set_source_rgba(r, g, b, 0.45)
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
            _area(cr, ACCENT, y0, y1, 0.16)
            cr.move_to(run[0][0], py(run[0][1]))
            for x, v in run[1:]:
                cr.line_to(x, py(v))
            _line(cr, ACCENT, 1.8)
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
        cr.set_source_rgba(r, g, b, 0.08)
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
        _area(cr, ACCENT, y0, y1, 0.14)
        # line coloured volt -> amber -> red from cool to hot
        grad = cairo.LinearGradient(x0, 0, x1, 0)
        grad.add_color_stop_rgb(0, *rgba(ACCENT)[:3])
        grad.add_color_stop_rgb(0.62, *rgba(ACCENT)[:3])
        grad.add_color_stop_rgb(0.82, *rgba(WARN)[:3])
        grad.add_color_stop_rgb(1, *rgba(HOT)[:3])
        curve()
        cr.set_source(grad)
        cr.set_line_width(2.2)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
        cr.restore()
        temp, pct = self.live
        if temp is not None and self.T_MIN <= temp <= self.T_MAX:
            x = self._px(temp)
            cr.set_source_rgba(*rgba(TEXT))
            cr.set_line_width(1)
            cr.set_dash([3, 4])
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
            if not locked and self.dragging == i:
                cr.arc(cx, cy, 13, 0, 2 * math.pi)
                cr.set_source_rgba(*rgba(ACCENT)[:3], 0.16)
                cr.fill()
            cr.arc(cx, cy, 7 if self.dragging == i else 5.5, 0, 2 * math.pi)
            cr.set_source_rgba(*rgba(BG))
            cr.fill_preserve()
            cr.set_source_rgba(*rgba(FAINT if locked else ACCENT))
            cr.set_line_width(2)
            cr.stroke()
            if self.dragging == i:
                draw_text(cr, f"{p}%", cx, cy - 26, 12, TEXT, bold=True, align="center")

"""Long-term history: the service samples temperatures, fans and load all the time.

Samples are appended to one JSON-lines file per day (/var/lib/nitrosense/history/) and
kept for RETENTION_DAYS; a second small log keeps SSD wear counters (never pruned).
query() condenses any range into at most `points` buckets so the GUI draws it cheaply.
"""

from __future__ import annotations

import glob
import json
import logging
import os
import threading
import time

log = logging.getLogger("nitrosense.history")

INTERVAL = 30            # seconds between samples
RETENTION_DAYS = 30
SMART_EVERY = 6 * 3600   # SSD counters are logged every 6 hours
RANGES = {"1h": 3600, "6h": 6 * 3600, "24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}
# metric -> is a temperature (averaged, with max kept); the rest are plain averages
# bat: charge %, pw: W drawn from the battery, cpw/gpw/sys: CPU package / GPU / platform watts,
# fq: mean CPU MHz, thr/pl: % of the interval the CPU was thermally / power limited
FIELDS = ("cpu", "gpu", "ssd", "cf", "gf", "load", "bat", "pw", "cpw", "gpw", "sys", "fq", "thr", "pl")
HOT = {"cpu": 90, "gpu": 85}  # same "attention" limits as alerts.py
PEAK_FIELDS = ("cpu", "gpu", "ssd", "pw", "cpw", "gpw", "sys")  # series also carry their bucket max
_FIELD_SET = frozenset(FIELDS)


def _line_time(line: str) -> int | None:
    """The t of a history line without decoding it (lines are written as {"t":<int>,...})."""
    if not line.startswith('{"t":'):
        return None
    end = line.find(",", 5)
    try:
        return int(line[5:end] if end > 0 else line[5:].rstrip().rstrip("}"))
    except ValueError:
        return None


def _file_day_start(path: str) -> float | None:
    """Local midnight that starts the day a history-YYYYMMDD.jsonl file holds."""
    try:
        return time.mktime(time.strptime(os.path.basename(path), "history-%Y%m%d.jsonl"))
    except (ValueError, OverflowError):
        return None


class _Buckets:
    """Samples summed into buckets aligned on multiples of step, plus whole-range stats."""

    __slots__ = ("step", "buckets", "stats", "hot", "total", "t_min", "t_max")

    def __init__(self, step: float) -> None:
        self.step = step
        self.buckets: dict[int, dict[str, list]] = {}  # bucket -> field -> [sum, count, peak]
        self.stats: dict[str, list] = {}  # field -> [min, max, sum, count]
        self.hot = {k: 0 for k in HOT}
        self.total = 0
        self.t_min = float("inf")
        self.t_max = float("-inf")

    def add(self, row: dict) -> None:
        t = row.get("t", 0)
        self.total += 1
        self.t_min = min(self.t_min, t)
        self.t_max = max(self.t_max, t)
        b = int(t // self.step)
        cells = self.buckets.get(b)
        if cells is None:
            cells = self.buckets[b] = {}
        stats = self.stats
        for k, v in row.items():
            if v is None or k not in _FIELD_SET:
                continue
            c = cells.get(k)
            if c is None:
                cells[k] = [v, 1, v]
            else:
                c[0] += v
                c[1] += 1
                if v > c[2]:
                    c[2] = v
            s = stats.get(k)
            if s is None:
                stats[k] = [v, v, v, 1]
            else:
                if v < s[0]:
                    s[0] = v
                if v > s[1]:
                    s[1] = v
                s[2] += v
                s[3] += 1
        for k, limit in HOT.items():
            if (row.get(k) or 0) >= limit:
                self.hot[k] += 1

    def merge(self, other: _Buckets) -> None:
        """Add another range's buckets (copied: the other one may be a cached day)."""
        self.total += other.total
        self.t_min = min(self.t_min, other.t_min)
        self.t_max = max(self.t_max, other.t_max)
        for b, cells in other.buckets.items():
            mine = self.buckets.get(b)
            if mine is None:
                self.buckets[b] = {k: list(c) for k, c in cells.items()}
                continue
            for k, c in cells.items():
                m = mine.get(k)
                if m is None:
                    mine[k] = list(c)
                else:
                    m[0] += c[0]
                    m[1] += c[1]
                    if c[2] > m[2]:
                        m[2] = c[2]
        for k, s in other.stats.items():
            m = self.stats.get(k)
            if m is None:
                self.stats[k] = list(s)
            else:
                if s[0] < m[0]:
                    m[0] = s[0]
                if s[1] > m[1]:
                    m[1] = s[1]
                m[2] += s[2]
                m[3] += s[3]
        for k, v in other.hot.items():
            self.hot[k] += v


class Recorder:
    def __init__(self, directory: str, interval: int = INTERVAL,
                 retention_days: int = RETENTION_DAYS) -> None:
        self.dir = directory
        self.interval = interval
        self.retention = retention_days * 86400
        self.lock = threading.Lock()
        self._last_smart = 0.0
        self._last_battery = 0.0
        self._cache: dict[str, tuple[float, dict]] = {}
        # (day file, step) -> ((mtime_ns, size), buckets of that whole day)
        self._day_cache: dict[tuple[str, float], tuple[tuple[int, int], _Buckets]] = {}

    # ------------------------------------------------------------- writing
    def _day_file(self, t: float) -> str:
        return os.path.join(self.dir, time.strftime("history-%Y%m%d.jsonl", time.localtime(t)))

    @property
    def _smart_file(self) -> str:
        return os.path.join(self.dir, "smart.jsonl")

    def _append(self, path: str, obj: dict) -> None:
        os.makedirs(self.dir, exist_ok=True)
        with open(path, "a") as f:
            f.write(json.dumps(obj, separators=(",", ":")) + "\n")

    def record(self, sample: dict, t: float | None = None) -> None:
        """Append one sample; None values (sensor missing, GPU asleep) are left out."""
        t = time.time() if t is None else t
        row = {"t": int(t)}
        for k in FIELDS:
            v = sample.get(k)
            if v is not None:
                row[k] = round(float(v), 1)
        if len(row) == 1:
            return
        with self.lock:
            self._append(self._day_file(t), row)

    def record_smart(self, smart: dict, t: float | None = None) -> bool:
        """Log SSD wear counters at most every SMART_EVERY seconds. -> True when written."""
        t = time.time() if t is None else t
        if t - self._last_smart < SMART_EVERY:
            return False
        row = {"t": int(t)}
        for name, s in smart.items():
            keys = ("percentage_used", "bytes_written", "bytes_read", "power_on_hours",
                    "unsafe_shutdowns", "media_errors", "available_spare")
            # only NVMe drives report all of these (ATA ones have their own, different counters)
            if isinstance(s, dict) and "error" not in s and not s.get("ata") and all(k in s for k in keys):
                row[name] = {k: s[k] for k in keys}
        if len(row) == 1:
            return False
        self._last_smart = t
        with self.lock:
            self._append(self._smart_file, row)
        return True

    @property
    def _battery_file(self) -> str:
        return os.path.join(self.dir, "battery.jsonl")

    def record_battery(self, batteries: list[dict], t: float | None = None) -> bool:
        """Log battery health at most every SMART_EVERY seconds. -> True when written."""
        t = time.time() if t is None else t
        if t - self._last_battery < SMART_EVERY:
            return False
        row = {"t": int(t)}
        for b in batteries:
            if b.get("health") is not None:
                row[b["name"]] = {"health": round(b["health"], 2), "full": round(b["energy_full"], 2),
                                  "design": round(b["energy_design"], 2), "cycles": b.get("cycles")}
        if len(row) == 1:
            return False
        self._last_battery = t
        with self.lock:
            self._append(self._battery_file, row)
        return True

    def prune(self, now: float | None = None) -> int:
        now = time.time() if now is None else now
        cutoff = time.strftime("history-%Y%m%d.jsonl", time.localtime(now - self.retention))
        removed = 0
        for path in glob.glob(os.path.join(self.dir, "history-*.jsonl")):
            if os.path.basename(path) < cutoff:
                try:
                    os.unlink(path)
                    removed += 1
                except OSError:
                    pass
        return removed

    # ------------------------------------------------------------- reading
    def _day_paths(self, since: float, until: float) -> list[str]:
        day = since - since % 86400 - 86400  # start a day early: file names use local time
        paths = set()
        while day <= until + 86400:
            paths.add(self._day_file(day))
            day += 86400
        return sorted(paths)

    @staticmethod
    def _file_rows(path: str, since: float | None = None, until: float | None = None):
        """Rows of one day file, optionally only those with since <= t <= until."""
        try:
            with open(path) as f:
                for line in f:
                    if since is not None:
                        t = _line_time(line)
                        if t is not None and not since <= t <= until:
                            continue  # out of range: skip it without decoding the JSON
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue  # a half-written last line after a crash
                    if since is None or since <= row.get("t", 0) <= until:
                        yield row
        except OSError:
            return

    def _rows(self, since: float, until: float):
        for path in self._day_paths(since, until):
            yield from self._file_rows(path, since, until)

    def _closed_day(self, path: str, step: float) -> _Buckets | None:
        """Buckets of a past day's file, cached: a day that has ended doesn't change any more."""
        try:
            st = os.stat(path)
        except OSError:
            return None
        key = (path, step)
        cached = self._day_cache.get(key)
        if cached and cached[0] == (st.st_mtime_ns, st.st_size):
            return cached[1]
        agg = _Buckets(step)
        for row in self._file_rows(path):
            agg.add(row)
        self._day_cache[key] = ((st.st_mtime_ns, st.st_size), agg)
        return agg

    def _smart_rows(self, since: float, path: str | None = None) -> list[dict]:
        out = []
        try:
            with open(path or self._smart_file) as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if row.get("t", 0) >= since:
                        out.append(row)
        except OSError:
            pass
        return out

    def query(self, range_key: str, points: int = 240, now: float | None = None) -> dict:
        span = RANGES[range_key]
        now = time.time() if now is None else now
        cached = self._cache.get(range_key)
        if cached and now - cached[0] < 15:
            return cached[1]
        since = now - span
        step = max(self.interval, span / points)
        # Buckets sit on multiples of step, so a past day's buckets can be computed once and kept.
        agg = _Buckets(step)
        today = self._day_file(now)
        used = set()
        for path in self._day_paths(since, now):
            start = _file_day_start(path)
            day = None
            if path < today and start is not None and start >= since:
                day = self._closed_day(path, step)
            if day is not None and day.t_min >= since and day.t_max <= now:
                agg.merge(day)
                used.add((path, step))
            else:  # today, the day the range starts in, or a file with odd timestamps
                for row in self._file_rows(path, since, now):
                    agg.add(row)
        for key in [k for k in self._day_cache if k[1] == step and k not in used]:
            del self._day_cache[key]  # pruned or out of range now
        first = int(since // step)
        series = []
        for b in range(first, int(now // step) + 1):
            cells = agg.buckets.get(b)
            if not cells:
                continue
            point = {"t": int(b * step)}
            for k in FIELDS:
                c = cells.get(k)
                if c:
                    point[k] = round(c[0] / c[1], 1)
                    if k in PEAK_FIELDS:
                        point[k + "_max"] = c[2]
            series.append(point)
        summary = {k: {"min": s[0], "max": s[1], "avg": round(s[2] / s[3], 1), "n": s[3]}
                   for k, s in agg.stats.items()}
        smart = self._smart_rows(since)
        result = {
            "range": range_key, "span": span, "step": step, "interval": self.interval,
            "samples": agg.total, "coverage_s": agg.total * self.interval,
            "series": series, "summary": summary,
            "hot_minutes": {k: round(v * self.interval / 60) for k, v in agg.hot.items()},
            "smart": self._smart_trend(smart),
            "battery": self._battery_trend(self._smart_rows(since, self._battery_file)),
        }
        self._cache[range_key] = (now, result)
        return result

    @staticmethod
    def _smart_trend(rows: list[dict]) -> dict:
        """Change in SSD counters between the first and last log entry of the range."""
        trend: dict = {}
        if len(rows) < 2:
            return trend
        first, last = rows[0], rows[-1]
        for name in last:
            if name == "t" or name not in first:
                continue
            a, b = first[name], last[name]
            trend[name] = {
                "days": round((last["t"] - first["t"]) / 86400, 1),
                "written": b["bytes_written"] - a["bytes_written"],
                "read": b["bytes_read"] - a["bytes_read"],
                "wear": b["percentage_used"] - a["percentage_used"],
                "unsafe": b["unsafe_shutdowns"] - a["unsafe_shutdowns"],
                "media_errors": b["media_errors"] - a["media_errors"],
            }
        return trend

    @staticmethod
    def _battery_trend(rows: list[dict]) -> dict:
        """Health and cycle change between the first and last battery log entry of the range."""
        trend: dict = {}
        if len(rows) < 2:
            return trend
        first, last = rows[0], rows[-1]
        for name in last:
            if name == "t" or name not in first:
                continue
            a, b = first[name], last[name]
            trend[name] = {"days": round((last["t"] - first["t"]) / 86400, 1),
                           "health": round(b["health"] - a["health"], 2),
                           "cycles": (b["cycles"] or 0) - (a["cycles"] or 0)}
        return trend

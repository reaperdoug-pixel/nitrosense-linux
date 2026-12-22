import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fake_hw import make_daemon  # noqa: E402

from nitrosense import alerts, disks, history, watcher  # noqa: E402
from nitrosense.daemon import ValidationError  # noqa: E402

NOW = 1_800_000_000.0


def smart(used=5, written=1000, unsafe=3):
    return {"nvme0": {"percentage_used": used, "bytes_written": written, "bytes_read": 2 * written,
                      "power_on_hours": 100, "unsafe_shutdowns": unsafe, "media_errors": 0,
                      "available_spare": 100}}


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.rec = history.Recorder(self.dir, interval=30)

    def test_query_buckets_and_summary(self):
        for i in range(120):  # one hour of samples, CPU ramps 50 -> 69.5
            self.rec.record({"cpu": 50 + i / 6, "gpu": None, "load": 10}, NOW - 3600 + i * 30)
        r = self.rec.query("1h", points=12, now=NOW)
        self.assertEqual(r["samples"], 120)
        self.assertLessEqual(len(r["series"]), 13)
        self.assertNotIn("gpu", r["summary"])
        self.assertAlmostEqual(r["summary"]["cpu"]["min"], 50, delta=0.1)
        self.assertAlmostEqual(r["summary"]["cpu"]["max"], 69.8, delta=0.2)
        self.assertEqual(r["hot_minutes"], {"cpu": 0, "gpu": 0})
        first = r["series"][0]
        self.assertLessEqual(first["cpu"], first["cpu_max"])

    def test_hot_minutes(self):
        for i in range(10):
            self.rec.record({"cpu": 92, "gpu": 60}, NOW - 600 + i * 30)
        self.assertEqual(self.rec.query("1h", now=NOW)["hot_minutes"]["cpu"], 5)

    def test_range_excludes_old_samples_and_survives_garbage(self):
        self.rec.record({"cpu": 99}, NOW - 2 * 86400)
        self.rec.record({"cpu": 40}, NOW - 60)
        with open(self.rec._day_file(NOW - 60), "a") as f:
            f.write('{"t": 1\n')  # half-written line
        r = self.rec.query("24h", now=NOW)
        self.assertEqual(r["summary"]["cpu"]["max"], 40)

    def test_empty_sample_is_skipped(self):
        self.rec.record({"cpu": None}, NOW)
        self.assertEqual(os.listdir(self.dir), [])

    def test_prune_keeps_recent_days(self):
        self.rec.record({"cpu": 1}, NOW - 40 * 86400)
        self.rec.record({"cpu": 2}, NOW - 5 * 86400)
        self.assertEqual(self.rec.prune(NOW), 1)
        self.assertEqual(len(os.listdir(self.dir)), 1)

    def test_smart_log_and_trend(self):
        self.assertTrue(self.rec.record_smart(smart(5, 1000, 3), NOW - 3 * 86400))
        self.assertFalse(self.rec.record_smart(smart(5, 1500, 3), NOW - 3 * 86400 + 60))  # too soon
        self.assertTrue(self.rec.record_smart(smart(6, 4000, 5), NOW - 60))
        t = self.rec.query("7d", now=NOW)["smart"]["nvme0"]
        self.assertEqual((t["written"], t["wear"], t["unsafe"]), (3000, 1, 2))
        self.assertAlmostEqual(t["days"], 3, delta=0.1)

    def _fill(self, days, every=300, seed=1):
        import random
        rng = random.Random(seed)
        for i in range(int(days * 86400 / every)):
            t = NOW - days * 86400 + i * every
            self.rec.record({"cpu": rng.uniform(40, 95), "gpu": rng.choice([None, rng.uniform(40, 90)]),
                             "load": rng.uniform(0, 100), "pw": None}, t)

    @staticmethod
    def _brute(rec, key, now, points=240):
        """The query computed directly from every stored row, for comparison."""
        span = history.RANGES[key]
        since = now - span
        step = max(rec.interval, span / points)
        rows = [r for path in sorted(os.listdir(rec.dir)) if path.startswith("history-")
                for r in history.Recorder._file_rows(os.path.join(rec.dir, path))
                if since <= r["t"] <= now]
        series = {}
        for r in rows:
            p = series.setdefault(int(r["t"] // step), {})
            for k in history.FIELDS:
                if r.get(k) is not None:
                    p.setdefault(k, []).append(r[k])
        out = []
        for b in sorted(series):
            point = {"t": int(b * step)}
            for k, vs in series[b].items():
                point[k] = round(sum(vs) / len(vs), 1)
                if k in history.PEAK_FIELDS:
                    point[k + "_max"] = max(vs)
            out.append(point)
        summary = {}
        for k in history.FIELDS:
            vs = [r[k] for r in rows if r.get(k) is not None]
            if vs:
                summary[k] = {"min": min(vs), "max": max(vs), "avg": round(sum(vs) / len(vs), 1),
                              "n": len(vs)}
        hot = {k: round(sum((r.get(k) or 0) >= lim for r in rows) * rec.interval / 60)
               for k, lim in history.HOT.items()}
        return len(rows), out, summary, hot

    def assertMatchesBrute(self, r, brute):
        total, series, summary, hot = brute
        self.assertEqual(r["samples"], total)
        self.assertEqual(r["hot_minutes"], hot)
        self.assertEqual([p["t"] for p in r["series"]], [p["t"] for p in series])
        for got, want in zip(r["series"], series):
            self.assertEqual(got.keys(), want.keys())
            for k in want:  # sums may add up in another order: allow the last rounding step
                self.assertAlmostEqual(got[k], want[k], delta=0.1001)
        self.assertEqual(summary.keys(), r["summary"].keys())
        for k in summary:
            for f in ("min", "max", "n"):
                self.assertEqual(r["summary"][k][f], summary[k][f])
            self.assertAlmostEqual(r["summary"][k]["avg"], summary[k]["avg"], delta=0.1001)

    def test_every_range_matches_the_rows(self):
        self._fill(days=9)
        for key in history.RANGES:
            with self.subTest(key=key):
                self.rec._cache.clear()
                self.assertMatchesBrute(self.rec.query(key, now=NOW), self._brute(self.rec, key, NOW))

    def test_cached_days_give_the_same_answer(self):
        self._fill(days=9)
        cold = self.rec.query("7d", now=NOW)
        self.assertTrue(self.rec._day_cache)  # whole past days were kept
        self.rec._cache.clear()
        self.assertEqual(self.rec.query("7d", now=NOW), cold)
        fresh = history.Recorder(self.dir, interval=30)
        self.assertEqual(fresh.query("7d", now=NOW), cold)

    def test_cached_day_is_reread_when_its_file_changes(self):
        self._fill(days=3)
        self.rec.query("7d", now=NOW)
        self.rec._cache.clear()
        self.rec.record({"cpu": 99.5}, NOW - 2 * 86400 + 7)  # a late row in a closed day
        r = self.rec.query("7d", now=NOW)
        self.assertEqual(r["summary"]["cpu"]["max"], 99.5)
        self.assertMatchesBrute(r, self._brute(self.rec, "7d", NOW))

    def test_series_buckets_are_aligned(self):
        self._fill(days=2)
        a = self.rec.query("24h", now=NOW)
        self.rec._cache.clear()
        b = self.rec.query("24h", now=NOW + 37)
        step = a["step"]
        self.assertTrue(all(p["t"] % step == 0 for p in a["series"] + b["series"]))
        self.assertEqual(a["series"][5]["t"], b["series"][5]["t"])  # no jitter between refreshes

    def test_line_time(self):
        self.assertEqual(history._line_time('{"t":1800000000,"cpu":50.0}\n'), 1800000000)
        self.assertEqual(history._line_time('{"t":17}\n'), 17)
        self.assertEqual(history._line_time('{"t": 1\n'), 1)
        self.assertIsNone(history._line_time('{"cpu":1,"t":5}\n'))
        self.assertIsNone(history._line_time('{"t":x,\n'))

    def test_smart_errors_are_ignored(self):
        self.assertFalse(self.rec.record_smart({"nvme0": {"error": "x"}}, NOW))


class DaemonHistoryTests(unittest.TestCase):
    def test_command(self):
        d = make_daemon()
        self.assertEqual(d.handle({"cmd": "history"}), {"ok": True, "history": None})
        d.recorder = history.Recorder(tempfile.mkdtemp())
        d.record_sample()
        r = d.handle({"cmd": "history", "range": "1h"})
        self.assertTrue(r["ok"])
        self.assertGreaterEqual(r["history"]["samples"], 1)
        self.assertIn("cpu", r["history"]["summary"])
        with self.assertRaises(ValidationError):
            d.handle({"cmd": "history", "range": "forever"})


class ThrottleTests(unittest.TestCase):
    WARN_HOT = [(disks.WARN, "temp:CPU", "hot")]
    CRIT_HOT = [(disks.CRIT, "temp:CPU", "very hot")]

    def test_new_worse_and_reminders(self):
        t = watcher.Throttle(remind=100)
        warn, crit = self.WARN_HOT, self.CRIT_HOT
        self.assertEqual(t.filter(warn, 0), warn)       # new
        self.assertEqual(t.filter(warn, 10), [])        # unchanged
        self.assertEqual(t.filter(crit, 20), crit)      # worse
        self.assertEqual(t.filter(crit, 60), [])        # reminder not due
        self.assertEqual(t.filter(crit, 130), crit)     # critical reminder
        self.assertEqual(t.filter([], 140), [])         # gone, gap starts here
        self.assertEqual(t.filter(warn, 150), [])       # back after 10 s: same episode
        self.assertEqual(t.filter([], 200), [])
        self.assertEqual(t.filter(warn, 260), warn)     # 60 s gone: notifies again

    def test_warning_is_never_repeated(self):
        t = watcher.Throttle(remind=1)
        warn = [(disks.WARN, "disk:nvme0", "wear")]
        t.filter(warn, 0)
        self.assertEqual(t.filter(warn, 10_000), [])

    def test_alert_oscillating_around_the_limit_notifies_once(self):
        """CPU between 89 and 90 °C: the alert comes and goes every round for 10 minutes."""
        t = watcher.Throttle()
        sent = []
        for now in range(0, 600, watcher.POLL):
            sent += t.filter(self.WARN_HOT if now % 10 == 0 else [], now)
        self.assertEqual(sent, self.WARN_HOT)

    def test_return_before_60_seconds_of_gap_is_silent(self):
        t = watcher.Throttle()
        self.assertEqual(t.filter(self.WARN_HOT, 0), self.WARN_HOT)
        for gone_at in (100, 200):
            t.filter([], gone_at)
            self.assertEqual(t.filter(self.WARN_HOT, gone_at + 59), [])  # still the same alert

    def test_return_after_60_seconds_of_gap_notifies_again(self):
        t = watcher.Throttle()
        self.assertEqual(t.filter(self.WARN_HOT, 0), self.WARN_HOT)
        self.assertEqual(t.filter([], 100), [])          # gap starts at 100
        self.assertEqual(t.filter(self.WARN_HOT, 160), self.WARN_HOT)  # 60 s gone

    def test_alert_gone_for_long_is_forgotten_even_without_returning(self):
        t = watcher.Throttle()
        t.filter(self.WARN_HOT, 0)
        t.filter([], 100)
        self.assertEqual(t.filter([], 400), [])          # the gap is already longer than 60 s
        self.assertEqual(t.filter(self.WARN_HOT, 405), self.WARN_HOT)

    def test_worse_alert_notifies_at_once_when_it_returns(self):
        t = watcher.Throttle()
        self.assertEqual(t.filter(self.WARN_HOT, 0), self.WARN_HOT)
        self.assertEqual(t.filter([], 5), [])
        self.assertEqual(t.filter(self.CRIT_HOT, 10), self.CRIT_HOT)  # worse: immediate
        self.assertEqual(t.filter([], 15), [])
        self.assertEqual(t.filter(self.CRIT_HOT, 20), [])             # same level, still silent

    def test_critical_reminder_is_unaffected_by_the_gap(self):
        t = watcher.Throttle(remind=100)
        crit = self.CRIT_HOT
        self.assertEqual(t.filter(crit, 0), crit)
        self.assertEqual(t.filter([], 5), [])
        self.assertEqual(t.filter(crit, 10), [])         # back too soon, same level
        self.assertEqual(t.filter(crit, 105), crit)      # the reminder still fires


class WindowThrottleTests(unittest.TestCase):
    """The window (no GTK here) notifies through the watcher's Throttle with remind=None."""

    WARN_HOT = [(disks.WARN, "temp:CPU", "hot")]
    CRIT_HOT = [(disks.CRIT, "temp:CPU", "very hot")]

    def test_reminders_can_be_turned_off(self):
        t = watcher.Throttle(remind=None)
        crit = self.CRIT_HOT
        self.assertEqual(t.filter(crit, 0), crit)
        self.assertEqual(t.filter(crit, 10_000), [])     # no reminder, however long it lasts
        self.assertEqual(t.filter([], 10_005), [])       # gap starts here
        self.assertEqual(t.filter(crit, 10_010), [])     # back too soon: same episode
        self.assertEqual(t.filter([], 10_020), [])
        self.assertEqual(t.filter(crit, 10_080), crit)   # 60 s gone: notifies again

    def test_window_rounds_around_the_limit_notify_once(self):
        """The window polls once a second: 10 minutes hovering at the limit -> one popup."""
        t = watcher.Throttle(remind=None)
        sent = []
        for now in range(600):
            sent += t.filter(self.WARN_HOT if now % 3 else [], now)
        self.assertEqual(sent, self.WARN_HOT)

    def test_worse_alert_still_notifies_at_once(self):
        t = watcher.Throttle(remind=None)
        self.assertEqual(t.filter(self.WARN_HOT, 0), self.WARN_HOT)
        self.assertEqual(t.filter([], 1), [])
        self.assertEqual(t.filter(self.CRIT_HOT, 2), self.CRIT_HOT)

    def test_banner_follows_every_round_while_the_popup_is_throttled(self):
        """alerts.evaluate() (what the banner shows) is not throttled, only the popups are."""
        t = watcher.Throttle(remind=None)
        banner, popups = [], []
        for i, temp in enumerate((89, 90, 89, 90, 89, 90)):  # CPU around the 90 C limit
            found = alerts.evaluate(temp, None, None, None, [], [], None)
            banner.append(bool(found))
            popups += t.filter(found, 1000 + i)
        self.assertEqual(banner, [False, True, False, True, False, True])
        self.assertEqual(len(popups), 1)
        self.assertEqual(popups[0][1], "temp:CPU")


class LockTests(unittest.TestCase):
    def test_single_instance(self):
        old = watcher.LOCK_PATH
        watcher.LOCK_PATH = os.path.join(tempfile.mkdtemp(), "w.lock")
        try:
            self.assertFalse(watcher.running())
            held = watcher.acquire_lock()
            self.assertIsNotNone(held)
            self.assertTrue(watcher.running())
            self.assertIsNone(watcher.acquire_lock())
            held.close()
            self.assertFalse(watcher.running())
        finally:
            watcher.LOCK_PATH = old


if __name__ == "__main__":
    unittest.main()

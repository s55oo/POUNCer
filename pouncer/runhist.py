"""Does a station usually RUN (call CQ) or S&P? From its past contest logs.

Uses S53ZO's public Hamradio-Contest-logs-Archives on GitHub: the ``SH6``
shards (``logs_XX.sqlite``, XX = crc32(CALL) & 0xff) index every log by
callsign; its logs of the last 6 years of the same contest and mode (else
its other contests in that mode) are downloaded and their frequencies and
times looked at: how much of it was RUN, and how many
hours the station was on the air. A station that rarely runs, or is only on
for a few hours provides a historical opportunity hint, not a departure forecast.
Stations that never sent a log are covered by the archive's reconstructed
logs (built from other stations' logs; a lower bound, marked ``rec``).

Lookups run in background threads and are cached on disk, with weekly revalidation
and a one-day limit on negative results. No internet / no logs = no info.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import sqlite3
import threading
import time
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from . import historydb, weekly
from .urgency import (HOURS_CAP as RARE_HOURS, RUN_THRESHOLD as RARE_RUN_PCT,
                      ARCHIVE_PREFIXES as CONTESTS)

log = logging.getLogger(__name__)

# Warm-up lists (server/warmlist.py, built by GitHub Actions in POUNCer's repo):
# CW contests and, separately, the phone (SSB) versions - activity differs.
WARMUP_URL = "https://github.com/s55oo/POUNCer/releases/download/warmup/warm.sqlite"
WARMUP_SSB_URL = "https://github.com/s55oo/POUNCer/releases/download/warmup/warm-ssb.sqlite"
ARCHIVE_URL = "https://raw.githubusercontent.com/s53zo/Hamradio-Contest-logs-Archives/main/"
YEARS_BACK = 6        # logs of the last 6 years (+ this year) are used
MAX_LOGS = 6          # at most this many logs per call (downloaded in parallel)
FETCH_PARALLEL = 12   # downloads at once over all lookups
WORKERS = 8           # lookups in parallel (a new band = many new calls)
MIN_QSOS = 30         # fewer QSOs than this = not enough to tell
MIN_BAND_QSOS = 20    # per band: fewer measurable QSOs than this = use the overall run %
RUN_KHZ = 0.3         # same frequency (kHz) as one of the last 2 QSOs = running
OFF_MINUTES = 30      # a pause longer than this between QSOs = off time
# Logs without CAT give only the band edge as frequency (28000, 14000 ...):
# every QSO "on the same frequency" would look like one long run. Those QSOs
# are left out of the run % (common in SSB logs).
BAND_ONLY_KHZ = {1800, 3500, 7000, 10100, 14000, 18068, 21000, 24890, 28000, 50000}

_MODES = {"CW": "CW", "SSB": "PH", "PH": "PH", "USB": "PH", "LSB": "PH",
          "RTTY": "RTTY", "FT8": "DIGI", "FT4": "DIGI"}


def shard_name(call: str) -> str:
    return f"logs_{zlib.crc32(call.upper().encode()) & 0xff:02x}.sqlite"


def archive_target(n1mm_contest: str, mode: str) -> tuple[str | None, str]:
    """(archive contest folder or None, archive mode) for N1MM's contest."""
    name = (n1mm_contest or "").upper().replace(" ", "")
    contest = next((v for k, v in CONTESTS.items() if name.startswith(k)), None)
    return contest, _MODES.get((mode or "CW").upper(), "CW")


def pick_logs(
    rows: list[tuple], contest: str | None, mode: str, this_year: int | None = None
) -> tuple[list[str], bool]:
    """(paths, reconstructed?) of the logs to measure, newest first.

    Only the last YEARS_BACK years. Same contest + mode first (e.g. CQWW CW
    2020-2025, up to MAX_LOGS); if the station has none, its other contests
    in the same mode (other CW contests). Submitted logs only; reconstructed
    logs (built from other stations' logs) only when it never sent one.

    ``rows`` = (path, contest, year, mode) from a shard.
    """
    import datetime

    first = (this_year or datetime.date.today().year) - YEARS_BACK
    recent = [r for r in rows if (r[2] or 0) >= first]
    real = [r for r in recent if not r[0].startswith("RECONSTRUCTED_LOGS/")]
    rebuilt = [r for r in recent if r[0].startswith("RECONSTRUCTED_LOGS/")]
    for pool, rec in ((real, False), (rebuilt, True)):
        for want in ((lambda r: r[1] == contest and r[3] == mode),
                     (lambda r: r[3] == mode)):
            # Compact shards may assign different row IDs. Break ties by stable path.
            hits = sorted((r for r in pool if want(r)), key=lambda r: (r[2] or 0, r[0]), reverse=True)
            if hits:
                return [r[0] for r in hits[:MAX_LOGS]], rec
    return [], False


def on_air_hours(cabrillo: str) -> float:
    """Hours on the air: time between QSOs, pauses over OFF_MINUTES = off."""
    import datetime

    times = []
    for line in cabrillo.splitlines():
        if line.startswith("QSO:"):
            parts = line.split()
            try:
                times.append(datetime.datetime.strptime(parts[3] + parts[4], "%Y-%m-%d%H%M"))
            except (IndexError, ValueError):
                continue
    times.sort()
    minutes = sum(
        gap for gap in ((b - a).total_seconds() / 60 for a, b in zip(times, times[1:]))
        if gap <= OFF_MINUTES
    )
    return minutes / 60


def qso_count(cabrillo: str) -> int:
    """All QSO lines (with or without a usable frequency) - for hours."""
    return sum(1 for line in cabrillo.splitlines() if line.startswith("QSO:"))


def constant_exchange(cabrillo: str) -> str | None:
    """The sent exchange (Cabrillo ``QSO:`` field 7: freq, mode, date, time,
    call1, RST1, exch1, call2 ...) of the first usable line - the
    submitter's own exchange, assumed constant through the log (e.g. KVP's
    two-digit licence-year number, v0.7.226). None if there is no QSO line
    or it carries no exchange; a multi-token exchange is left as its first
    token (most contests' Cabrillo exchange is a single token)."""
    for line in cabrillo.splitlines():
        if line.startswith("QSO:"):
            parts = line.split()
            if len(parts) > 7 and parts[7]:
                return parts[7]
    return None


def run_share_by_band(cabrillo: str) -> dict[str, tuple[int, int]]:
    """{band: (QSOs running, QSOs with a real frequency)} - e.g. a station
    that runs on 20 m but only S&Ps on 80 m. Band-only frequencies (no CAT)
    are left out, as in ``run_share``."""
    from .bands import band_from_khz

    out: dict[str, list[int]] = {}
    last: dict[int, list[float]] = {}
    for line in cabrillo.splitlines():
        if not line.startswith("QSO:"):
            continue
        parts = line.split()
        try:
            freq = float(parts[1])
        except (IndexError, ValueError):
            continue
        if freq < 1800 or freq in BAND_ONLY_KHZ:
            continue
        label = band_from_khz(freq)
        if not label:
            continue
        key = int(freq // 1000)
        prev = last.setdefault(key, [])
        tally = out.setdefault(label, [0, 0])
        tally[1] += 1
        if any(abs(freq - p) <= RUN_KHZ for p in prev):
            tally[0] += 1
        prev.append(freq)
        del prev[:-2]
    return {b: (r, t) for b, (r, t) in out.items()}


def summarize(stats: list[tuple]) -> dict | None:
    """Run %, run % per band and hours from per-log stats
    ``(run, measurable_qsos, hours, all_qsos, {band: (run, total)})``.
    A log without usable frequencies still gives its hours (run % unknown);
    None = too few QSOs to tell anything."""
    stats = [st for st in stats if st[3] > 0]
    if sum(st[3] for st in stats) < MIN_QSOS:
        return None
    run = sum(st[0] for st in stats)
    total = sum(st[1] for st in stats)
    bands: dict[str, list[int]] = {}
    for st in stats:
        for b, (r, t) in st[4].items():
            acc = bands.setdefault(b, [0, 0])
            acc[0] += r
            acc[1] += t
    return {
        "run": round(100 * run / total) if total >= MIN_QSOS else None,
        "hours": sum(st[2] for st in stats) / len(stats),
        "hours_unrounded": True,
        "bands": {b: round(100 * r / t) for b, (r, t) in sorted(bands.items())
                  if t >= MIN_BAND_QSOS},
        "logs": len(stats),
    }


def _has_bands(path: str) -> bool:
    """Warm-up list with the per-band run % (built from v0.7.40 on)?"""
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return "bands" in {r[1] for r in con.execute("PRAGMA table_info(warm)")}
        finally:
            con.close()
    except sqlite3.Error:
        return False


def run_share(cabrillo: str) -> tuple[int, int]:
    """(QSOs made on the same frequency as one of the last two on that
    band, all QSOs). Two back, so a multi-op's second station interleaving
    on the band doesn't hide the runner."""
    run = total = 0
    last: dict[int, list[float]] = {}
    for line in cabrillo.splitlines():
        if not line.startswith("QSO:"):
            continue
        parts = line.split()
        try:
            freq = float(parts[1])
        except (IndexError, ValueError):
            continue
        if freq < 1800 or freq in BAND_ONLY_KHZ:  # band only, no real kHz - can't tell
            continue
        band = int(freq // 1000)
        prev = last.setdefault(band, [])
        total += 1
        if any(abs(freq - p) <= RUN_KHZ for p in prev):
            run += 1
        prev.append(freq)
        del prev[:-2]
    return run, total


class RunHistory:
    """Background lookups of how often a call runs; ``get()`` never blocks."""

    def __init__(
        self, cache_dir: str, fetch=None, base_url: str = ARCHIVE_URL, server: str = "",
        run_list: str = "",
    ) -> None:
        self.cache_dir = cache_dir
        self.base_url = base_url
        self._fetch = fetch or self._http_get
        self._download_fetch = fetch
        self._file = os.path.join(cache_dir, "runhist.sqlite")
        self._lock = threading.Lock()
        self._revision = 0
        self._asked: set[str] = set()
        self._queue = queue.Queue()
        self._sources = {}
        self._dirty = set()
        self._retry = {}
        self._index_retry = {}
        self._index_version = {}
        self._reading = threading.local()
        self._warm_locks = {kind: threading.Lock() for kind in ("CW", "SSB")}
        self._generation = 0
        try:
            rows = historydb.load(self._file)
        except (OSError, ValueError, sqlite3.Error) as exc:
            log.warning("History cache unreadable: %s", exc)
            rows = {}
        self._results = {k: v for k, (v, _) in rows.items()}
        self._stamps = {k: t for k, (_, t) in rows.items()}
        self._by_index = {}
        for key in self._stamps:
            self._by_index.setdefault(shard_name(key.split("|", 1)[0]), set()).add(key)
        if not os.path.exists(self._file):
            self._dirty.update(rows)
        # Optional run list server (server/runlist.py): whole contest list in
        # one request, so most calls are known before they are ever spotted.
        self.server = server.rstrip("/")
        self.on_learn = None  # callback(key, value) after a lookup (team sharing)
        self.warm_status = ""  # e.g. "23456 stations known in advance"
        self._lists: dict[tuple, threading.Event] = {}
        self._save_lock = threading.Lock()
        # Batch incremental SQLite writes during bursts of spots.
        self._saved_at = float("-inf")     # never saved yet: the first save goes at once
        self._save_timer: threading.Timer | None = None
        self._fetch_slots = threading.BoundedSemaphore(FETCH_PARALLEL)
        self._shard_locks: dict[str, threading.Lock] = {}
        if run_list:
            self.load_run_list(run_list)
        for i in range(WORKERS):
            threading.Thread(target=self._worker, name=f"runhist{i}", daemon=True).start()

    def warm_up(self, url: str = WARMUP_URL, max_age_days: float = 7,
                ssb_url: str | None = WARMUP_SSB_URL) -> None:
        """In the background: load the ready-made warm-up lists (run % and
        hours for every station of the big contests, built on GitHub) - the
        CW one and, separately, the SSB one - from the cache, and download a
        fresh one when missing, due on Friday or older than ``max_age_days``."""
        lists = [("CW", url, "warm.sqlite", "warm-up.txt")]
        if ssb_url:
            lists.append(("SSB", ssb_url, "warm-ssb.sqlite", "warm-up-ssb.txt"))
        for kind, u, name, txt in lists:
            threading.Thread(target=self._warm_one, args=(kind, u, name, txt, max_age_days),
                             name=f"warmup-{kind}", daemon=True).start()

    def _warm_one(self, kind: str, url: str, name: str, txt: str, max_age_days: float) -> bool:
        with self._warm_locks[kind]:
            return self._refresh_warm(kind, url, name, txt, max_age_days)

    def _refresh_warm(self, kind, url, name, txt, max_age_days):
        path = os.path.join(self.cache_dir, name)
        if os.path.exists(path) and path not in self._sources:
            self._load_warm(path, downloaded=False, kind=kind, txt=txt)
        now = time.time()
        checked = weekly.read_stamp(path + ".checked")
        if (max_age_days > 0 and path in self._sources and not weekly.due(checked, now)
                and now - checked < max_age_days * 86400 and _has_bands(path)):
            return True
        try:
            historydb.download(url, path, self._download_fetch, warm=True)
            if not self._load_warm(path, downloaded=True, url=url, max_age_days=max_age_days,
                                   kind=kind, txt=txt):
                return False
            weekly.write_stamp(path + ".checked", now)
            return True
        except Exception as exc:
            self._set_warm(kind, None, f"warm-up download failed: {exc}")
            log.info("warm-up %s download from %s failed: %s", kind, url, exc)
            return False

    def _set_warm(self, kind: str, n: int | None, text: str) -> None:
        """One list's state -> ``warm_status`` for all, e.g. "CW 46044 + SSB
        38120 stations known in advance (downloaded 2026-10-14 08:30)"."""
        with self._lock:
            states = getattr(self, "_warm_states", {})
            states[kind] = (n, text)
            self._warm_states = states
            ok = [(k, v) for k, v in states.items() if v[0]]
            bad = [f"{k} list: {v[1]}" for k, v in states.items() if not v[0]]
            if ok:
                when = max(v[1] for _k, v in ok)
                status = (" + ".join(f"{k} {v[0]}" for k, v in ok)
                          + f" stations known in advance (downloaded {when})")
                self.warm_status = "; ".join([status] + bad)
            else:
                self.warm_status = "; ".join(bad)

    def _load_warm(self, path: str, downloaded: bool, url: str = "",
                   max_age_days: float = 7, kind: str = "CW",
                   txt: str = "warm-up.txt") -> bool:
        """Load a warm-up list; status shows when it was downloaded. After a
        new download also write ``txt`` next to it (what, when, from where)."""
        n = self.load_run_list(path)
        if not n:
            self._set_warm(kind, None, "list unreadable")
            return False
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))
        self._set_warm(kind, n, when)
        if not downloaded:
            return True
        info = {}
        try:
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                info = dict(con.execute("SELECT key, value FROM info"))
            finally:
                con.close()
        except sqlite3.Error:
            pass
        refresh = time.strftime("%Y-%m-%d UTC", time.gmtime(weekly.next_friday(time.time())))
        lines = [
            f"POUNCer warm-up list ({kind})",
            f"Downloaded:  {when}",
            f"Stations:    {n}",
            f"Contests:    {info.get('contests', '?')}",
            f"Years:       {info.get('years', '?')}",
            f"Built:       {info.get('built', '?')}",
            f"From:        {url}",
            f"Next check:  {refresh} (checked again after that)",
            f"File:        {os.path.basename(path)} (delete it to download again)",
        ]
        try:
            with open(os.path.join(self.cache_dir, txt), "w",
                      encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
        except OSError as exc:
            log.info("%s: %s", txt, exc)

        return True

    def load_run_list(self, path: str) -> int:
        """Load a ready-made run list (runlist.sqlite from server/runlist.py):
        newest year per call, contest and mode. Those calls are known at once,
        no download. Returns how many were loaded."""
        if not os.path.exists(path):
            return 0
        try:
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                tables = {r[0] for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                if "warm" in tables:  # warm-up list: aggregated, with hours
                    unrounded = ("info" in tables and con.execute(
                        "SELECT value FROM info WHERE key='hours_unrounded'"
                    ).fetchone() == ("1",))
                    cols = {r[1] for r in con.execute("PRAGMA table_info(warm)")}
                    sel = "SELECT call, contest, mode, run, hours, rec"
                    sel += ", bands FROM warm" if "bands" in cols else ", NULL FROM warm"
                    rows = []
                    for c, ct, m, r, h, rec, bands in con.execute(sel):
                        if not all(isinstance(k, str) and k for k in (c, ct, m)):
                            raise ValueError("Invalid warm list key")
                        value = {"run": r, "hours": h, "rec": bool(rec), "history_contests": [ct]}
                        if unrounded:
                            value["hours_unrounded"] = True
                        if bands:
                            try:
                                per_band = json.loads(bands)
                            except ValueError:
                                per_band = None
                            if isinstance(per_band, dict) and per_band:
                                value["bands"] = per_band
                        rows.append((c, ct, m, value))
                else:                 # runlist.sqlite (server/runlist.py)
                    rows = [(c, ct, m, {"run": r}) for c, ct, m, r in con.execute(
                        "SELECT call, contest, mode, run FROM runs r WHERE year ="
                        " (SELECT MAX(year) FROM runs WHERE call = r.call"
                        " AND contest = r.contest AND mode = r.mode)")]
            finally:
                con.close()
        except (sqlite3.Error, ValueError, TypeError) as exc:
            log.warning("run list %s unreadable: %s", path, exc)
            return 0
        if not rows:
            return 0
        with self._lock:
            incoming = {f"{c.upper()}|{ct}|{m}": v for c, ct, m, v in rows}
            for key, value in incoming.items():
                old = self._results.get(key)
                if old and old.get("hours_unrounded") and not value.get("hours_unrounded"):
                    incoming[key] = old  # never downgrade precise minutes to legacy rounded data
            old_keys = self._sources.get(path, set())
            changed = old_keys != incoming.keys() or any(
                self._results.get(k) != v for k, v in incoming.items())
            for key in old_keys - incoming.keys():
                self._results.pop(key, None)
            for key, value in incoming.items():
                if key in self._stamps:
                    del self._stamps[key]
                    self._by_index[shard_name(key.split("|", 1)[0])].discard(key)
                    self._dirty.add(key)
                self._results[key] = value
            self._sources[path] = set(incoming)
            if changed:
                self._revision += 1
        if not getattr(self, "_warm_states", None):
            self.warm_status = f"{len(rows)} stations known in advance"
        log.info("run list %s: %d entries", path, len(rows))
        return len(rows)

    def _learn(self, key, value):
        self._results[key] = value
        self._stamps[key] = time.time()
        self._by_index.setdefault(shard_name(key.split("|", 1)[0]), set()).add(key)
        self._dirty.add(key)

    def merge(self, data: dict) -> int:
        """Take results learned elsewhere (team peers); never overwrites."""
        added = 0
        with self._lock:
            for key, value in data.items():
                if isinstance(key, str) and key.count("|") == 2 and key not in self._results:
                    if isinstance(value, dict):
                        self._learn(key, value)
                        added += 1
            if added:
                self._revision += 1
        if added:
            self._save()
        return added

    def snapshot(self) -> dict:
        """Everything known (for a team peer that just joined)."""
        with self._lock:
            now = time.time()
            return {k: v for k, v in self._results.items() if v is not None and self._fresh(k, now)}

    @property
    def revision(self) -> int:
        """Change counter for main-thread presentation; never invokes Tk."""
        with self._lock:
            return self._revision

    def _fresh(self, key, now):
        if key not in self._results:
            return False
        stamp = self._stamps.get(key)
        return stamp is None or (not weekly.due(stamp, now) and
                                 (self._results[key] is not None or now - stamp < 86400))

    def get(self, call: str, n1mm_contest: str, mode: str,
            band: str | None = None) -> dict | None:
        """{"run": %, "hours": h or None, "rec": bool, "band": band or None,
        "exchange": str or None} (None = unknown / not looked up yet). With
        ``band``: the run % on that band when its logs have enough QSOs
        there ("band" set), else the overall run %. "run" can be None (logs
        without frequencies: hours only). "exchange" is the call's own sent
        exchange in its newest archived log of this contest - set even when
        "run"/"hours" are None (too few QSOs for those, v0.7.226), since a
        single QSO already tells it; the field is generic (the Cabrillo
        sent-exchange token), useful for any contest whose exchange multiplier
        is stable per call (KVP's licence year), misleading for one that
        isn't (don't read it for a contest that doesn't need it)."""
        contest, amode = archive_target(n1mm_contest, mode)
        key = f"{call.upper()}|{contest or '*'}|{amode}"
        with self._lock:
            info = self._results.get(key)
            if info and band and band in (info.get("bands") or {}):
                info = {**info, "run": info["bands"][band], "band": band}
            now = time.time()
            if self._fresh(key, now):
                return info
            if self._retry.get(key, 0) > now:
                return info
            if self.server and contest and (contest, amode) not in self._lists:
                ready = self._lists[(contest, amode)] = threading.Event()
                threading.Thread(target=self._load_list, args=(contest, amode, ready, self._generation),
                                 daemon=True).start()
            if key not in self._asked:
                self._asked.add(key)
                self._queue.put((key, call.upper(), contest, amode, self._generation))
        return info

    def _load_list(self, contest: str, mode: str, ready, generation) -> None:
        """Whole run list for a contest + mode from the run list server."""
        try:
            data = json.loads(self._fetch(
                f"{self.server}/runs?contest={quote(contest)}&mode={quote(mode)}"
            ))
            with self._lock:
                if generation != self._generation:
                    return
                changed = False
                for call, pct in data.items():
                    key = f"{call.upper()}|{contest}|{mode}"
                    if self._results.get(key) is None:
                        self._learn(key, {"run": pct})
                        changed = True
                if changed:
                    self._revision += 1
            log.info("run list %s %s: %d calls from %s", contest, mode, len(data), self.server)
            self._save()
        except Exception as exc:  # server down: per-call lookups still work
            log.info("run list server %s: %s", self.server, exc)
        finally:
            ready.set()

    def _worker(self) -> None:
        while True:
            key, call, contest, mode, generation = self._queue.get()
            with self._lock:
                if generation != self._generation:
                    continue
                loading = self._lists.get((contest, mode))
            if loading is not None:
                loading.wait(15)
            with self._lock:
                if generation != self._generation:
                    continue
                if self._fresh(key, time.time()):
                    self._asked.discard(key)
                    continue
                self._reading.version = self._index_version.get(shard_name(call), 0)
                self._reading.stale = False
            try:
                pct = self._lookup(call, contest, mode)
            except Exception as exc:
                log.info("run history %s: %s", call, exc)
                with self._lock:
                    if generation == self._generation:
                        self._asked.discard(key)
                        self._retry[key] = time.time() + 3600
                continue
            with self._lock:
                if generation != self._generation:
                    continue
                self._asked.discard(key)
                if self._fresh(key, time.time()):
                    continue
                name = shard_name(call)
                if self._reading.version != self._index_version.get(name, 0):
                    continue  # index replaced while measuring the station's logs
                if self._reading.stale:
                    self._retry[key] = time.time() + 3600
                    if pct and not self._results.get(key):
                        self._learn(key, pct)
                        self._stamps[key] = 0
                        self._revision += 1
                    continue  # stale misses and results must not propagate to peers
                self._retry.pop(key, None)
                self._learn(key, pct)
                self._revision += 1
            self._save()
            if pct is not None and self.on_learn is not None:  # tell the team
                try:
                    self.on_learn(key, pct)
                except Exception:
                    pass

    SAVE_EVERY_S = 30.0

    def _save(self) -> None:
        """Ask for a save: now if the last one is old enough, else once
        later (one timer) - many lookups in a row give one write."""
        with self._save_lock:
            wait = self.SAVE_EVERY_S - (time.monotonic() - self._saved_at)
            if wait > 0:
                if self._save_timer is None:
                    t = threading.Timer(wait, self.flush)
                    t.daemon = True
                    self._save_timer = t
                    t.start()
                return
        self.flush()

    def flush(self) -> None:
        """Commit changed rows now (also at exit)."""
        with self._save_lock:
            if self._save_timer is not None:
                self._save_timer.cancel()
                self._save_timer = None
            self._saved_at = time.monotonic()
            with self._lock:
                changes = {k: (self._results[k], self._stamps[k]) if k in self._stamps else None
                           for k in self._dirty}
                self._dirty.clear()
            if changes:
                try:
                    historydb.save(self._file, changes)
                except (OSError, sqlite3.Error):
                    with self._lock:
                        self._dirty.update(changes)
                    log.exception("Could not save run history")

    def refresh_on_demand(self):
        for i in range(256):
            name = f"logs_{i:02x}.sqlite"
            with self._lock:
                lock = self._shard_locks.setdefault(name, threading.Lock())
            with lock:
                try:
                    os.remove(os.path.join(self.cache_dir, "SH6", name + ".checked"))
                except FileNotFoundError:
                    pass
        self.invalidate()

    def invalidate(self, clear=False):
        with self._lock:
            self._generation += 1
            self._asked.clear()
            for ready in self._lists.values():
                ready.set()
            self._lists.clear()
            self._retry.clear()
            self._index_retry.clear()
            self._dirty.update(self._stamps)
            if clear:
                for key in self._stamps:
                    self._results.pop(key, None)
                self._stamps.clear()
                self._by_index.clear()
            else:
                self._stamps = dict.fromkeys(self._stamps, 0)
            self._revision += 1
        self.flush()

    def index(self, name, call=None, force=False, canceled=None):
        shard = os.path.join(self.cache_dir, "SH6", name)
        with self._lock:
            shard_lock = self._shard_locks.setdefault(name, threading.Lock())
        with shard_lock:
            now = time.time()
            changed = stale = False
            if force or not os.path.exists(shard) or weekly.due(
                    weekly.read_stamp(shard + ".checked"), now):
                try:
                    if not force and self._index_retry.get(name, 0) > now:
                        raise BlockingIOError("Index refresh deferred after failure")
                    changed = historydb.download_shard(self.base_url + "SH6/" + name, shard,
                                                       self._download_fetch, canceled)
                    weekly.write_stamp(shard + ".checked", now)
                    self._index_retry.pop(name, None)
                except Exception:
                    if self._index_retry.get(name, 0) <= now:
                        self._index_retry[name] = now + 3600
                    if call is None or not os.path.exists(shard):
                        raise
                    stale = True
            if changed:
                with self._lock:
                    self._index_version[name] = self._index_version.get(name, 0) + 1
                    keys = self._by_index.get(name, ())
                    for key in keys:
                        self._stamps[key] = 0
                        self._retry.pop(key, None)
                    self._dirty.update(keys)
                    if keys:
                        self._revision += 1
                if keys:
                    self._save()
            if call is None:
                return changed
            self._reading.stale = stale
            self._reading.version = self._index_version.get(name, 0)
            return self._index_rows(shard, call)

    @staticmethod
    def _index_rows(shard, call):
        con = sqlite3.connect(f"file:{shard}?mode=ro", uri=True)
        try:
            rows = con.execute(
                "SELECT path, contest, year, mode FROM logs WHERE callsign = ?", (call,)
            ).fetchall()
        finally:
            con.close()
        return rows

    def _lookup(self, call: str, contest: str | None, mode: str) -> dict | None:
        rows = self.index(shard_name(call), call)
        paths, rec = pick_logs(rows, contest, mode)
        if not paths:
            return None

        def measure(path: str) -> tuple:
            with self._fetch_slots:
                text = self._fetch(self.base_url + quote(path)).decode("latin-1", "replace")
            r, t = run_share(text)
            return r, t, on_air_hours(text), qso_count(text), run_share_by_band(text), \
                constant_exchange(text)

        with ThreadPoolExecutor(max_workers=len(paths)) as pool:
            stats = list(pool.map(measure, paths))
        # run %: over all QSOs of those logs (overall and per band);
        # hours: average per contest; exchange: the newest log that has one
        # (paths is newest-first) - known even from a single QSO, so it does
        # not wait on MIN_QSOS like run %/hours do (v0.7.226)
        exchange = next((st[5] for st in stats if st[5]), None)
        out = summarize(stats)
        if out is None:
            if exchange is None:
                return None
            out = {}
        out["exchange"] = exchange
        out["rec"] = rec
        contexts = [r[1] for r in rows if r[0] in paths]
        out["history_contests"] = (sorted(set(contexts)) if contexts and
                                   all(isinstance(c, str) and c.strip() for c in contexts) else [])
        return out

    @staticmethod
    def _http_get(url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "POUNCer"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read()

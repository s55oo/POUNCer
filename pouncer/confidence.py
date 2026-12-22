"""Confidence of a spot, 0 - 100 (v0.7.251): how sure the spot collector's
evidence makes us that this call is really on this frequency now - read
only, it never changes what the collector selects or sends.

The evidence per station (call + band) is the latest report of each distinct
receiver (skimmer / node, its SSID ignored) in the last ``WINDOW_S``, within
``KHZ`` of the frequency. Score:

- receivers (or the server's Q:n, when higher - n skimmers merged upstream):
  1 -> 35, 2 -> 60, 3 -> 72, 4 -> 80, 5 -> 85, 6+ -> 90
- GoCluster rated it V (validated): at least 85
- the frequency is backed by other receivers / GoCluster: +5
- the call was corrected by the collector: -15
- a person's spot with no receiver evidence: 60
Clamped to 5 - 99. Shown in the list (Conf), sortable, Min Conf filter.
"""

from __future__ import annotations

from collections import OrderedDict
import time

from .native import _pouncer

WINDOW_S = 600
KHZ = 0.5
MAX_CALLS = 20000

_BY_N = {0: 20, 1: 35, 2: 60, 3: 72, 4: 80, 5: 85}


def score(receivers: int, quality: int = 0, validated: bool = False,
          backed: bool = False, corrected: bool = False, person: bool = False) -> int:
    if _pouncer:
        return _pouncer.score(int(receivers or 0), int(quality or 0), bool(validated),
                              bool(backed), bool(corrected), bool(person))
    n = max(int(receivers or 0), int(quality or 0))
    if person and n == 0:
        return 60
    s = _BY_N.get(n, 90)
    if validated:
        s = max(s, 85)
    if backed:
        s += 5
    if corrected:
        s -= 15
    return max(5, min(99, s))


class Evidence:
    """The latest report of each receiver per (call, band)."""

    def __init__(self, clock=time.time) -> None:
        self.clock = clock
        self._by = OrderedDict()            # (call, band) -> {receiver: (kHz, t, Q, V)}

    def note(self, call: str, band, khz: float, receiver: str, quality: int = 0,
             validated: bool = False, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        key = ((call or "").upper(), band)
        rec = (receiver or "?").upper().split("-")[0]
        self._by.setdefault(key, {})[rec] = (float(khz), now, int(quality or 0), bool(validated))
        self._by.move_to_end(key)
        if len(self._by) > MAX_CALLS:
            self._by.popitem(last=False)

    def prune(self, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        for key in list(self._by):
            rows = {r: v for r, v in self._by[key].items() if now - v[1] <= WINDOW_S}
            if rows:
                self._by[key] = rows
            else:
                del self._by[key]

    def count(self, call: str, band, khz: float, now: float | None = None):
        """(receivers, best Q, validated) near khz in the window."""
        now = self.clock() if now is None else now
        rows = self._by.get(((call or "").upper(), band), {})
        n, q, v = 0, 0, False
        for k, t, qq, vv in rows.values():
            if now - t <= WINDOW_S and abs(k - float(khz)) <= KHZ:
                n += 1
                q = max(q, qq)
                v = v or vv
        return n, q, v


class NativeEvidence:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.core = _pouncer.Evidence(WINDOW_S, KHZ, MAX_CALLS)

    def note(self, call, band, khz, receiver, quality=0, validated=False, now=None):
        self.core.note(((call or "").upper(), band), (receiver or "?").upper().split("-")[0],
                       float(khz), self.clock() if now is None else now,
                       int(quality or 0), bool(validated))

    def prune(self, now=None):
        self.core.prune(self.clock() if now is None else now)

    def count(self, call, band, khz, now=None):
        return self.core.count(((call or "").upper(), band), float(khz),
                               self.clock() if now is None else now)


CollectorEvidence = NativeEvidence if _pouncer else Evidence

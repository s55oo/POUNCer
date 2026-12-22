"""UI-thread bridge to the receiver-aware spot-collector engine.

Readers enqueue original observations; the UI owns evidence and selection state.
Unwanted receivers can supply evidence without consuming an output episode.
"""
from collections import OrderedDict
from dataclasses import replace

from .native import SpotProcessor
from .spot_processing import _IndexedStore, parse_spot as parse_header
from .clusterserver import spot_comment, dx_line
from .config import TELNETS
from .bands import band_from_khz
from . import traffic


class Collector:
    def __init__(self, config=None, clock=None):
        from .confidence import CollectorEvidence
        self.evidence = CollectorEvidence(clock) if clock else CollectorEvidence()
        self.engine = SpotProcessor(config, **({"clock": clock} if clock else {}))
        self.enabled = None
        self.replay = None
        self.epochs = {}
        self.templates = OrderedDict()
        self.selected = OrderedDict()
        self.deferred = OrderedDict()
        self.cw_waiting = _IndexedStore(self.engine.config['max_entries'],
                                        self.engine.config['cw_conflict_seconds'],
                                        lambda pending: pending[0].at,
                                        {'call': lambda key, pending: key[:2]}, inclusive=True)
        self._active = None

    @staticmethod
    def role(cfg, spot):
        source = spot.feed_id or spot.source or "rbn"
        if source in TELNETS:
            n = 1 if source == "telnet" else int(source[-1])
            return getattr(cfg, f"telnet{n}_role", "cluster")
        return "rbn" if source in ("rbn", "http", "hamqth") or source.startswith("rbn:") else "cluster"

    @staticmethod
    def person(cfg, spot):
        """A person's spot (spotter without '-#') from a cluster Telnet: sent
        as it is, past the collector ([cluster] people_all, v0.7.245). Any
        mode except FT8 / FT4, which follow the Spots modes (v0.7.251)."""
        if not getattr(cfg, "cluster_people_all", True) or getattr(spot, "history", False):
            return False
        if (spot.spotter or "").endswith("-#"):
            return False
        return (spot.feed_id or spot.source or "") in TELNETS and             Collector.role(cfg, spot) in ("cluster", "gocluster")

    @staticmethod
    def wanted(app, spot, *, check_dx=True):
        cfg = app.cfg
        if check_dx:
            from .rbn import plausible_call
            if not plausible_call(spot.dxcall):
                return False
        mode = (spot.mode or "").upper()
        role = Collector.role(cfg, spot)
        skimmer = spot.spotter.endswith("-#") or role == "local"
        if not skimmer and (spot.feed_id or "").startswith("rbn"):
            return False
        if skimmer and mode not in getattr(cfg, "follow_modes", ("CW",)):
            return False
        if mode in traffic.DIGITAL and mode not in getattr(cfg, "follow_modes", ("CW",)):
            # FT8 / FT4 follow the Spots modes for people too (v0.7.251)
            return False
        filt = getattr(app, "spotter_filter", None)
        if filt is not None:
            accept = filt.accept if skimmer else getattr(filt, "people_accept", filt.accept)
            if not accept(spot.spotter):
                return False
        sf = getattr(app, "spotted_filter", None)
        if check_dx and sf is not None and not sf.accept(spot.dxcall):
            return False
        from .rbn import is_beacon
        if getattr(cfg, "hide_beacons", True) and is_beacon(spot):
            return False
        from .bands import band_hidden
        return not band_hidden(cfg, spot.freq_khz)

    def _convert(self, spot, output, evaluation=None):
        parsed = parse_header(output, self.engine.clock())
        if parsed is None:
            return replace(spot, collector_routed=False, collector_selected=True)
        freq_khz = parsed.frequency_hz / 1000
        if spot.raw_line:
            # A real wire line (telnet): keep its own layout, only fixing up
            # the frequency - the engine's own text keeps whatever precision
            # its input carried (.2f for a correction), never six decimals.
            start, end = parsed.freq_span
            freq_text = f"{freq_khz:.1f}".encode("ascii")
            raw_line = (output[:start] + freq_text + output[end:]).decode("latin-1")
        else:
            # No native line (e.g. the RBN HTTP feed): the engine's own text
            # is evidence serialization, not a display format - lay it out
            # the same DXSpider way a real telnet line already looks.
            raw_line = dx_line(spot.spotter, freq_khz, parsed.call, self._comment(spot), spot.time_utc)
        if evaluation is None:
            evaluation = self.engine.last_evaluation or {}
        corrected = spot.collector_corrected or parsed.call != spot.dxcall
        backed = evaluation.get("frequency_basis") in ("corroborated", "gocluster")
        conf, n = self.confidence_of(parsed.call, freq_khz, corrected=corrected, backed=backed)
        return replace(spot, dxcall=parsed.call, freq_khz=freq_khz,
                       raw_line=raw_line, collector_routed=False, collector_selected=True,
                       collector_corrected=corrected, collector_backed=backed,
                       confidence=conf, receivers=n)

    def refresh(self, app, call, freq_khz):
        """More evidence of a station already in the list: its rows' confidence
        goes up (or down, as reports age) - no new spot, no resend."""
        from .confidence import score
        spots = getattr(app, "spots", None)
        if not spots:
            return
        call = (call or "").upper()
        # Spot.key rounds to 100 Hz. Allow for rounding at both endpoints
        # and retain the exact 500 Hz comparison below.
        if len(spots) > 16:
            center = round(freq_khz * 10)
            nearby = (spots.get((call, f)) for f in range(center - 6, center + 7))
        else:
            nearby = spots.values()
        for s in nearby:
            if s is None:
                continue
            if s.dxcall.upper() != call or abs(s.freq_khz - freq_khz) > 0.5:
                continue
            n, q, v = self.evidence.count(call, band_from_khz(s.freq_khz), s.freq_khz)
            new = score(n, q, v, backed=s.collector_backed, corrected=s.collector_corrected,
                        person=not s.spotter.endswith("-#") and n == 0)
            if new != s.confidence or n != s.receivers:
                s.confidence, s.receivers = new, n
                app._dirty = True

    def confidence_of(self, call, freq_khz, corrected=False, person=False, backed=False):
        """(0 - 100, receivers) for this call here now - see confidence.py."""
        from .confidence import score
        n, q, v = self.evidence.count(call, band_from_khz(freq_khz), freq_khz)
        return score(n, q, v, backed=backed,
                     corrected=corrected, person=person), n

    def _sync(self, app):
        enabled = bool(getattr(app.cfg, "cluster_merge", True))
        if self.enabled is not None and enabled != self.enabled:
            self.engine = SpotProcessor(self.engine.config, clock=self.engine.clock)
            self.replay = None
            self.templates.clear()
            self.epochs.clear()
            self.selected.clear()
            self.deferred.clear()
            self.cw_waiting.clear()
        self.engine.admission = lambda obs, call, frequency: self._admission(app, obs, call, frequency)
        self.enabled = enabled
        self.cw_waiting.prune(self.engine.clock())

    @staticmethod
    def _comment(spot):
        comment = spot_comment(spot)
        return "" if spot.mode_guessed else comment  # a guessed API mode is not independent mode evidence

    @staticmethod
    def _wire(spot):
        if spot.raw_line:
            return spot.raw_line.encode("latin-1", "replace")
        # Evidence serialization must never use the width-limited display
        # formatter: clipping a receiver ID can invent an independent vote.
        stamp = f" {spot.time_utc}" if spot.time_utc else ""
        return (f"DX de {spot.spotter}: {spot.freq_khz:.6f} "
                f"{spot.dxcall} {Collector._comment(spot)}{stamp}").encode("latin-1", "replace")

    @staticmethod
    def _template_key(source, header):
        return (source, header.receiver_base, header.call, header.band, header.mode)

    @staticmethod
    def _deferred_key(spot):
        return spot.feed_id, spot.spotter, spot.key, spot.mode

    def _put(self, store, key, spot):
        store[key] = spot
        store.move_to_end(key)
        while len(store) > self.engine.config['max_entries']:
            store.popitem(last=False)

    def _remember(self, spots):
        for spot in spots:
            key = (spot.dxcall.upper(), band_from_khz(spot.freq_khz), spot.mode)
            self._put(self.selected, key, spot)
            if key[1] and spot.mode == 'CW':
                for waiting in list(self.cw_waiting.keys_for('call', (key[1].upper(), key[0]))):
                    del self.cw_waiting[waiting]
        return spots

    def _template(self, obs):
        if self._active is not None:
            source, wire, spot = self._active
            if source == obs.source and wire == obs.spot.raw:
                return spot
        return self.templates.get(self._template_key(obs.source, obs.spot))

    def _admission(self, app, obs, call, frequency):
        template = self._template(obs)
        return template is not None and self.wanted(
            app, replace(template, dxcall=call, freq_khz=frequency / 1000))

    def process(self, app, spot, *, replay=False):
        self._sync(app)
        source = spot.feed_id or spot.source or "rbn"
        epoch = (spot.feed_epoch, self.role(app.cfg, spot))
        if not replay:
            if source in self.epochs and self.epochs[source] != epoch:
                self.engine.reset_source(source)
            self.epochs[source] = epoch
        from .rbn import plausible_call
        if not plausible_call(spot.dxcall):
            # a busted decode ('C', 'CQ', 'TEST' ...): the engine cannot parse
            # it and would pass the line through untouched - to N1MM as call 'C'
            traffic.emit("collector", f"{spot.dxcall} {spot.freq_khz:.2f}: not a callsign - dropped")
            return self.drain(app, through=spot.arrived or spot.received)
        # Connection invalidation must precede any held correction evaluation.
        released = []
        if spot.history or not self.enabled:
            outputs = [replace(spot, collector_routed=False, collector_selected=True)] if self.wanted(app, spot) else []
            return self._remember(outputs) + self.drain(app, through=spot.arrived or spot.received)
        if self.person(app.cfg, spot):
            # A person's spot goes out as it is (v0.7.245); the engine still
            # learns from it as evidence. Not "selected": the same spot from
            # several Telnets is merged (sent once) downstream.
            self.engine.process(source, epoch[1], self._wire(spot), admit=False,
                                received_at=spot.arrived or spot.received)
            conf, n = self.confidence_of(spot.dxcall, spot.freq_khz, person=True)
            outputs = [replace(spot, collector_routed=False, collector_selected=False,
                               confidence=conf, receivers=n)] if self.wanted(app, spot) else []
            return outputs + self.drain(app, through=spot.arrived or spot.received)
        wire = self._wire(spot)
        header = parse_header(wire, self.engine.clock(), epoch[1])
        key = self._template_key(source, header) if header else None
        hold = self.engine.local_hold(key)
        received_at = spot.arrived or spot.received
        if hold is not None and (hold.force_original or
                self.engine.clock() >= hold.deadline and received_at >= hold.deadline):
            # Retire an old same-identity hold before a genuinely later packet
            # can replace it. Other timely queued evidence is learned first.
            released = self.drain(app, keys={key})
        receiver_wanted = self.wanted(app, spot, check_dx=False)
        self._active = (source, wire, spot)
        try:
            outputs = self.engine.process(
                source, epoch[1], wire, admit=receiver_wanted, replay=replay,
                received_at=spot.arrived or spot.received)
        finally:
            self._active = None
        hold = self.engine.local_hold(key)
        if hold is not None:
            # A stale/rejected repeat did not replace the held observation.
            if hold.observation is self.engine.last_observation:
                self._put(self.templates, key, spot)
        else:
            self.templates.pop(key, None)
        evaluation = self.engine.last_evaluation or {}
        if (header is not None and not replay and
                evaluation.get('reason') not in ('too-old', 'time-in-future')):
            try:
                self.evidence.note(header.call, band_from_khz(header.frequency_hz / 1000),
                                   header.frequency_hz / 1000, header.origin,
                                   getattr(header, "quality", 0),
                                   getattr(header, "confidence", "") == "V")
                self.refresh(app, header.call, header.frequency_hz / 1000)
            except Exception:  # noqa: BLE001 - evidence must not stop the spots
                pass
        deferred_key = self._deferred_key(spot)
        if not receiver_wanted:
            self._put(self.deferred, deferred_key, spot)
        elif evaluation.get('reason') == 'filtered' and header is not None:
            # Keep an already evaluated identity, never resurrect its old typo.
            candidate = self._convert(spot, header.render(
                evaluation['frequency_hz'], evaluation['call']))
            self._put(self.deferred, deferred_key, candidate)
        else:
            self.deferred.pop(deferred_key, None)
        selected = [self._convert(spot, output) for output in outputs]
        obs = self.engine.last_observation
        if obs is not None and not replay:
            if evaluation.get('reason') in ('cw-conflict-unconfirmed', 'cw-awaiting-confirmation', 'trial-alias'):
                self._wait_for_cw(obs, spot)
            elif not receiver_wanted:
                released.extend(self._confirm_waiting_cw(app, obs))
        if not replay and self.engine.last_observation is not None and receiver_wanted:
            self._note_observation(app, spot, evaluation)
        reason = evaluation.get('reason', '')
        if evaluation.get('occupant'):
            reason += (f" ({evaluation['occupant']} on frequency, "
                       f"{evaluation['support']}/{evaluation['required']} receivers for {evaluation['call']})")
        if evaluation and not outputs:
            u = getattr(app, "_unpub", None)
            if u is not None:
                u.note(spot, "collector: " + "; ".join(
                    str(value) for value in (reason, evaluation.get('frequency_basis'), evaluation.get('call'))
                    if value not in (None, '')))
        if evaluation and (not outputs or evaluation.get('frequency_basis') != 'input'):
            traffic.emit("collector", f"{spot.dxcall} {spot.freq_khz:.2f}: "
                         f"{reason}; {evaluation.get('frequency_basis', '')}")
        return released + self._remember(selected) + self.drain(app, through=received_at)

    def _wait_for_cw(self, obs, spot):
        if obs.spot.observed_at is not None:
            key = (obs.spot.band, obs.spot.call, obs.source, obs.spot.origin)
            self._put(self.cw_waiting, key, (obs, spot))

    def _confirm_waiting_cw(self, app, confirmer):
        identity = (confirmer.spot.band, confirmer.spot.call)
        for waiting, template in self.cw_waiting.values_for('call', identity):
            self._active = (waiting.source, waiting.spot.raw, template)
            try:
                outputs = self.engine.confirm_waiting_cw(waiting, confirmer)
            finally:
                self._active = None
            if outputs:
                self._note_observation(app, template, self.engine.last_evaluation)
                return self._remember([self._convert(template, output) for output in outputs])
        return []

    def _note_observation(self, app, spot, evaluation):
        observed = replace(spot, dxcall=evaluation.get('call', spot.dxcall),
                           freq_khz=evaluation.get('frequency_hz', spot.freq_khz * 1000) / 1000)
        note = getattr(app, "_note_own", None)
        if note is not None and not evaluation.get('held') and self.wanted(app, observed):
            note(observed)

    def drain(self, app, keys=None, through=None):
        self._sync(app)
        selected = []
        for event in self.engine.drain_local_holds(keys=keys, through=through):
            header = parse_header(event['input'], self.engine.clock())
            template = self.templates.pop(self._template_key(event['source'], header), None)
            if template is None:
                continue
            if not event['delta'].get('stale_spots'):
                self._note_observation(app, template, event['evaluation'])
            if event['evaluation'].get('reason') in ('cw-conflict-unconfirmed', 'cw-awaiting-confirmation', 'trial-alias'):
                self._wait_for_cw(event['observation'], template)
            for output in event['outputs']:
                selected.append(self._convert(template, output, event['evaluation']))
            if event['evaluation'].get('reason') == 'filtered':
                evaluation = event['evaluation']
                candidate = self._convert(template, header.render(
                    evaluation['frequency_hz'], evaluation['call']), evaluation)
                self._put(self.deferred, self._deferred_key(template), candidate)
        return self._remember(selected)

    def readmit(self, app):
        """Collect replay results synchronously for callers without a Tk loop."""
        return [s for batch in self.readmit_batches(app) for s in batch]

    def readmit_batches(self, app):
        """Replay selected records or previously filtered candidates, not rejects.

        Deferred candidates may consult retained evidence but cannot add votes.
        Previously suppressed outliers and corrected-away aliases are absent.
        """
        self._sync(app)
        # Yield even rejected candidates so Tk can budget a long scan.
        # A newer live observation may replace a candidate between slices.
        keys = {s.key for s in getattr(app, "_selected_pending", ())}
        selected_snapshot = list(self.selected.items())
        deferred_snapshot = list(self.deferred.items())
        for key, spot in selected_snapshot:
            if (self.selected.get(key) is spot and self.engine.clock() - spot.received <= 900
                    and spot.key not in app.spots and spot.key not in keys and self.wanted(app, spot)):
                keys.add(spot.key)
                yield [replace(spot, collector_routed=False, collector_selected=True)]
            else:
                yield []
        for key, spot in deferred_snapshot:
            batch = []
            if (self.deferred.get(key) is spot and
                    self.engine.clock() - spot.received <= self.engine.config['max_age_seconds']):
                for selected in self.process(app, spot, replay=True):
                    if selected.key not in app.spots and selected.key not in keys:
                        batch.append(selected)
                        keys.add(selected.key)
            yield batch

    def status(self):
        counts = self.engine.snapshot()
        text = (f"Collector: {'on' if self.enabled else 'off'} | "
                f"selected {counts.get('delivered_spots', 0)} | "
                f"repeats suppressed {counts.get('suppressed_repeats', 0)} | "
                f"CW conflicts held {counts.get('cw_conflicts_held', 0)} | "
                f"contest CW held {counts.get('cw_contest_held', 0)} | "
                f"moves confirmed {counts.get('confirmed_moves', 0)} | "
                f"calls corrected {counts.get('callsign_corrections', 0)}")
        rows = self.engine.alignment_snapshot()
        rows.sort(key=lambda row: (row['state'] != 'Ready', row['last_match_age_seconds'] or 0))
        for row in rows[:40]:
            offset = row['offset_hz']
            adjustment = 'unavailable' if offset is None else f'{offset:+.1f} Hz'
            text += (f"\n{row['source']} / {row['receiver']} / {row['band']}: "
                     f"{row['state']}, adjustment {adjustment}, "
                     f"{row['samples']}/{row['required']} fresh distinct calls")
            if row['rejection_reason']:
                text += f" ({row['rejection_reason']})"
        if len(rows) > 40:
            text += f"\n{len(rows) - 40} additional receiver/band rows omitted"
        return text

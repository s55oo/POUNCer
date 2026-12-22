"""Backend selection and adaptation of the Rust engine to the UI thread."""
from collections import Counter
import json
import math
import os
import time
from types import SimpleNamespace

from .spot_processing import SpotProcessor as PythonProcessor

# Bump together with native/src/lib.rs for incompatible binding changes.
_API_VERSION = 3
backend = os.environ.get("POUNCER_ENGINE", "auto").lower()
if backend not in ("auto", "python", "rust"):
    raise ValueError("POUNCER_ENGINE must be auto, python or rust")
_pouncer = None
if backend != "python":
    try:
        from . import _pouncer as extension
        if (getattr(extension, "API_VERSION", None) != _API_VERSION or
                not all(callable(getattr(extension, name, None))
                        for name in ("Processor", "Evidence", "rank", "score"))):
            raise ImportError("Incompatible pouncer._pouncer binding. "
                              "Rebuild with python tools/build_native.py")
        _pouncer = extension
    except ImportError:
        if backend == "rust":
            raise


class NativeProcessor:
    def __init__(self, config=None, clock=time.time, admission=None):
        self.config = PythonProcessor(config, clock=clock).config
        self.clock = clock
        settings = self.config.copy()
        settings.pop("trust_quality")
        self.core = _pouncer.Processor(json.dumps(settings))
        self.admission = admission
        self.last_evaluation = self.last_observation = None

    def process(self, source_id, role, line, history=False, admit=True,
                received_at=None, replay=False):
        self.last_observation = self.last_evaluation = None
        if received_at is not None and not math.isfinite(received_at):
            raise ValueError("received_at must be finite")
        failure = {}
        try:
            self.last_observation, self.last_evaluation, outputs = self.core.receive(
                source_id, role, line, self.clock(), history, admit, replay,
                self.config["contest_cw"], self.config["trust_quality"], received_at,
                self.admission, failure)
        except BaseException:
            self.last_observation = failure.get("observation")
            self.last_evaluation = failure.get("evaluation")
            raise
        return outputs

    def confirmed_cw(self, call, band, frequency_hz):
        return self.core.confirmed(call, band, frequency_hz, self.clock(), self.config["trust_quality"])

    def confirm_waiting_cw(self, waiting, confirmer):
        result = self.core.confirm(waiting, confirmer, self.clock(),
                                   self.config["trust_quality"], self.admission)
        if result is None:
            return []
        _, self.last_evaluation, outputs = result
        return outputs

    def drain_local_holds(self, force=False, keys=None, through=None):
        events = []
        failure = {}
        try:
            rows = self.core.drain(
                self.clock(), force, self.config["trust_quality"],
                None if keys is None else list(keys), through, self.admission, failure)
        except BaseException:
            self.last_evaluation = failure.get("evaluation")
            raise
        for (obs, evaluation, outputs), delta in rows:
            self.last_evaluation = evaluation
            events.append(dict(source=obs.source, input=obs.raw, observation=obs,
                               evaluation=evaluation, outputs=outputs,
                               delta=delta))
        return events

    def _hold(self, obs, deadline, reset):
        if self.last_observation and self.last_observation.sequence == obs.sequence:
            obs = self.last_observation
        return SimpleNamespace(observation=obs, deadline=deadline, force_original=reset)

    def local_hold(self, key):
        entry = self.core.hold(key) if key else None
        return self._hold(*entry) if entry else None

    @property
    def local_call_holds(self):
        return {key: self._hold(obs, deadline, reset)
                for key, obs, deadline, reset in self.core.holds()}

    def reset_source(self, source_id):
        self.core.reset(source_id, self.clock())

    def snapshot(self):
        return self.core.snapshot(self.clock())

    def alignment_snapshot(self, source_ids=None):
        sources = None if source_ids is None else sorted(set(source_ids))
        return json.loads(self.core.align(self.clock(), sources))

    @property
    def counts(self):
        return Counter(self.snapshot())

    @property
    def repeats(self):
        core = self.core

        class Episodes(set):
            def clear(self):
                core.clear_repeats()
                super().clear()
        return Episodes(core.repeats())

    @property
    def measurements(self):
        return self._records("measurements")

    def _records(self, name):
        return {(o.source, o.origin, o.call, o.band, o.mode): o for o in self.core.records(name)}

    @property
    def latest(self):
        return {(o.band, o.mode, o.call): o for o in self.core.records("latest")}

    @property
    def cw_reports(self):
        class Reports(dict):
            limit = self.config["cw_max_entries"]
        return Reports(self._records("cw"))


SpotProcessor = NativeProcessor if _pouncer else PythonProcessor

"""Cross-backend checks. Build with python tools/build_native.py first."""
import random
import time
import unittest

from pouncer.confidence import Evidence, NativeEvidence
from pouncer.native import _pouncer, NativeProcessor, PythonProcessor
from tests.test_collector_spot_processing import START, line, gc


@unittest.skipUnless(_pouncer, "requires the Rust extension")
class NativeTests(unittest.TestCase):
    def setUp(self):
        self.now = START
        self.engines = [cls({"contest_cw": True}, clock=lambda: self.now)
                        for cls in (PythonProcessor, NativeProcessor)]

    def compare(self, role, wire, **kwargs):
        results = []
        for engine in self.engines:
            out = engine.process(role, role, wire, **kwargs)
            results.append((out, engine.last_evaluation, engine.snapshot()))
        self.assertEqual(*results)
        return results[0][0]

    def test_bounded_display_evidence(self):
        from unittest.mock import patch
        with patch("pouncer.confidence.MAX_CALLS", 2):
            for cls in (Evidence, NativeEvidence):
                evidence = cls(clock=lambda: self.now)
                for call in ("K1A", "K1B", "K1A", "K1C"):
                    evidence.note(call, "20m", 14020, "RX")
                self.assertEqual([evidence.count(c, "20m", 14020)[0]
                                  for c in ("K1A", "K1B", "K1C")], [1, 0, 1])

    def test_alignment_requested_sources(self):
        self.compare("rbn", line())
        for ids in (None, [], ["missing", "rbn", "absent", "missing"]):
            self.assertEqual(*(engine.alignment_snapshot(ids) for engine in self.engines))

    def test_oversized_report(self):
        for number in (b"9" * 4301, b"-" + b"0" * 5000 + b"12"):
            self.compare("rbn", b"DX de X: 7000 K1A CW " + number + b" dB 1200Z")

    def test_mixed_routes(self):
        rng = random.Random(44)
        for engine in self.engines:
            engine.admission = lambda obs, call, hz: call != "K1ABC"
        for index in range(15000):
            self.now += rng.random() * .3
            role = rng.choice(["cluster", "rbn", "gocluster", "local"])
            source = role + str(rng.randrange(2))
            stamp = time.strftime("%H%MZ", time.gmtime(self.now - rng.choice([0, 0, 0, 7, 60])))
            call = rng.choice(["K1ABC", "K1ABD", "TK0C", "ES9C", "S53M", "S53MM", "S53R"])
            khz = rng.choice([7010, 7010.1, 7010.2, 7010.6, 7011.5, 14020, 14020.1])
            rx = rng.choice(["DL1AAA", "K3A", "F1BBB", "K1B", "DL1BBB", "K4C"]) + "-#"
            wire = (gc if role == "gocluster" else line)(call, khz, rx, stamp=stamp)
            options = dict(admit=rng.random() > .1, replay=rng.random() < .05,
                           received_at=self.now - rng.random() * 2)
            reset = rng.random() < .01
            results = []
            for engine in self.engines:
                if reset:
                    engine.reset_source(source)
                output = engine.process(source, role, wire, **options)
                evaluation = engine.last_evaluation
                events = engine.drain_local_holds(through=self.now - 1)
                for event in events:
                    event.pop("observation")
                    event["delta"] = {k: v for k, v in event["delta"].items() if v}
                results.append((output, evaluation, events))
            self.assertEqual(*results, msg=f"input {index} from {source}: {wire!r}")
        self.assertEqual(*(engine.snapshot() for engine in self.engines))

    def test_quality_and_line_endings(self):
        for i, suffix in enumerate((b"", b"\n")):
            self.assertTrue(self.compare("gocluster", gc(call=f"JA{i}XYZ") + suffix))
        short = b"DX de X1X-#: 14010 K1ABC".ljust(39) + b"CW 12 dB JO22 V 1200Z\n"
        self.assertTrue(self.compare("gocluster", short))
        self.compare("cluster", line(extra=b"Q:4*"))
        self.compare("cluster", line(extra=b"Q:4"))

    def test_contested_frequency_and_reset(self):
        for i in range(58):
            self.compare("rbn", line("ES9C", 7030, f"DL{i}A-#"))
        for rx in ("EA8/DF4UE-#", "GM0UDL-#"):
            self.assertFalse(self.compare("rbn", line("TK0C", 7030.1, rx)))
        for engine in self.engines:
            self.assertEqual(engine.last_evaluation["occupant"], "ES9C")
            engine.reset_source("rbn")
        self.compare("rbn", line("TK0C", 7030.1))

    def test_expired_replay_cannot_borrow_later_evidence(self):
        for rx in ("DL1AAA", "F1BBB"):
            self.compare("cluster", line("K1ABD", origin=rx), admit=False)
        self.compare("local", line("K1ABC"), replay=True, received_at=self.now - 4)
        self.assertEqual(self.engines[1].last_evaluation["call"], "K1ABC")

    def test_local_hold_and_watermark(self):
        for engine in self.engines:
            engine.config["contest_cw"] = False
        self.compare("cluster", line("S53M", origin="DL1AAA"))
        self.compare("local", line("S53MM"))
        self.now += 4
        events = []
        for engine in self.engines:
            self.assertFalse(engine.drain_local_holds(through=START))
            event, = engine.drain_local_holds()
            event.pop("observation")
            events.append(event)
        self.assertEqual(*events)

    def test_failed_admission_preserves_unrelated_releases(self):
        engine = self.engines[1]
        engine.config["contest_cw"] = False
        for f in (7010, 14010):
            engine.process("cluster", "cluster", line("S53M", f, "DL1AAA"))
            engine.process("local", "local", line("S53MM", f+.1))
        self.now += 4

        def admit(obs, call, hz):
            if hz > 10000000:
                raise ValueError("filter")
            return True

        engine.admission = admit
        with self.assertRaisesRegex(ValueError, "filter"):
            engine.drain_local_holds()
        engine.admission = None
        self.assertEqual(sum(len(e["outputs"]) for e in engine.drain_local_holds()), 2)
        self.assertFalse(engine.drain_local_holds())

    def test_evidence_and_rank(self):
        results = []
        for cls in Evidence, NativeEvidence:
            store = cls(clock=lambda: self.now)
            store.note("tk0c", "20m", 14020, "K1A-#", quality=9)
            store.note("TK0C", "20m", 14020, "K1A-1")
            store.note("TK0C", "20m", 14020.5, "K2B", validated=True)
            results.append([store.count("TK0C", "20m", 14020, now=START + age)
                            for age in (0, 600, 601)])
        self.assertEqual(*results)
        for reverse in (True, False):
            values = [None, 3, 0, 3, -1, None]
            order = sorted([1, 2, 3, 4], key=values.__getitem__, reverse=reverse)
            self.assertEqual(_pouncer.rank(values, reverse), order + [0, 5])

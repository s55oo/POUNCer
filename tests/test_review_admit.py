import unittest

from pouncer.native import _pouncer, NativeProcessor, PythonProcessor
from tests.test_collector_spot_processing import START, line


@unittest.skipUnless(_pouncer, "requires the Rust extension")
class AdmissionFailures(unittest.TestCase):
    def setUp(self):
        self.now = START
        self.engines = [cls(clock=lambda: self.now) for cls in (PythonProcessor, NativeProcessor)]

    def test_failed_input_replaces_diagnostics(self):
        evaluations = []
        for engine in self.engines:
            engine.process("cluster", "cluster", line("S53M"))
            error = ValueError("filter")

            def reject(obs, call, hz):
                raise error

            engine.admission = reject
            raw = line("K1ABC")
            with self.assertRaises(ValueError) as caught:
                engine.process("cluster", "cluster", raw)
            self.assertIs(caught.exception, error)
            self.assertEqual(engine.last_observation.spot.raw, raw)
            evaluations.append(engine.last_evaluation)
            with self.assertRaises(ValueError):
                engine.process("cluster", "invalid", raw)
            self.assertIsNone(engine.last_evaluation)
            self.assertIsNone(engine.last_observation)
        self.assertEqual(*evaluations)

    def test_due_hold_failure_stops_replacement(self):
        old = line("S53MM", 7010.1)
        for engine in self.engines:
            engine.process("cluster", "cluster", line("S53M", 7010, "DL1AAA"))
            engine.process("local", "local", old)
        self.now += 4
        evaluations = []
        for engine in self.engines:
            attempts = []

            def reject(obs, call, hz):
                attempts.append(obs.spot.raw)
                raise ValueError("filter")

            engine.admission = reject
            with self.assertRaisesRegex(ValueError, "filter"):
                engine.process("local", "local", line("S53MM", 7010.1, extra=b"new"))
            self.assertEqual(attempts, [old])
            self.assertIsNone(engine.last_observation)
            evaluations.append(engine.last_evaluation)
        self.assertEqual(*evaluations)
        for engine in self.engines:
            engine.admission = None
            self.assertEqual([e["outputs"] for e in engine.drain_local_holds()], [[old]])
            self.assertEqual(engine.drain_local_holds(), [])

    def test_failed_release_preserves_first_receiver_and_diagnostics(self):
        for same_key in (False, True):
            evaluations = []
            for cls in (PythonProcessor, NativeProcessor):
                self.now = START
                engine = cls(clock=lambda: self.now)
                engine.process("cluster", "cluster", line("S53M", 7010, "DL1AAA"))
                first = line("S53MM", 7010.1, "K1AAA-#")
                engine.process("local", "local", first)
                engine.process("local", "local", line("S53MM", 7010.1, "K2BBB-#"))
                self.now += 5

                def reject(obs, call, hz):
                    raise ValueError("filter")

                engine.admission = reject
                with self.assertRaisesRegex(ValueError, "filter"):
                    if same_key:
                        engine.process("local", "local", first)
                    else:
                        engine.drain_local_holds()
                evaluations.append(engine.last_evaluation)
                engine.admission = None
                events = engine.drain_local_holds()
                self.assertEqual([e["outputs"] for e in events], [[first], []])
            self.assertEqual(*evaluations)

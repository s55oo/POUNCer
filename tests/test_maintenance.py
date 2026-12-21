import gzip
import json
import logging
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from pouncer import diag, historydb, logclean, weekly
from pouncer.maintenance import Maintenance
from pouncer.runhist import RunHistory, shard_name


def shard(value):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "source")
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE logs(callsign, path, contest, year, mode)")
        db.execute("INSERT INTO logs VALUES ('A','a.log','CQWW',?,'CW')", (value,))
        db.commit()
        db.close()
        return path.read_bytes()


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = SimpleNamespace(run_history_dir=tmp.name, warmup=False)
        self.indexes = self.root / "SH6"
        self.indexes.mkdir()
        self.blob = shard(2025)
        for i in range(10):
            (self.indexes / f"logs_{i:02x}.sqlite").write_bytes(self.blob)
        self.fetch = Mock(return_value=self.blob)
        with patch("pouncer.runhist.WORKERS", 0):
            self.rh = RunHistory(tmp.name, fetch=self.fetch)
        self.job = Maintenance(SimpleNamespace(cfg=self.cfg, runhist=self.rh, scp=None))

    def test_same_sample_only_checks_five(self):
        self.assertEqual(self.job.sample(), 0)
        self.assertEqual(len(set(c.args[0] for c in self.fetch.call_args_list)), 5)
        self.assertFalse(weekly.due(weekly.read_stamp(self.job.sample_stamp), time.time()))
        self.assertFalse(self.job.changed.exists())

    def test_one_change_triggers_full_scan_without_repeating_sample(self):
        self.fetch.side_effect = [shard(2026)] + [self.blob] * 255
        self.assertEqual(self.job.sample(), 0)
        self.assertEqual(self.fetch.call_count, 256)
        self.assertEqual(len(set(c.args[0] for c in self.fetch.call_args_list)), 256)
        self.assertFalse(self.job.changed.exists())

    def test_failed_scan_resumes_and_cancel_stops(self):
        self.fetch.side_effect = [shard(2026)] + [self.blob] * 4 + [OSError()] * 6
        self.assertEqual(self.job.sample(), 3)
        self.assertTrue(self.job.changed.exists())
        def cancel(url):
            self.job.cancel.set()
            return self.blob
        self.fetch.side_effect = cancel
        with patch("time.time", return_value=time.time() + 3601):
            self.job.sample()
        self.assertFalse(self.job.changed.exists())
        self.assertIn("stopped", self.job.message)

    def test_validation_preserves_old_copy_and_no_success_stamp(self):
        self.fetch.return_value = b"SQLite format 3\0broken"
        with self.assertRaises(sqlite3.Error):
            self.rh.index("logs_00.sqlite")
        self.assertEqual((self.indexes / "logs_00.sqlite").read_bytes(), self.blob)
        self.assertFalse((self.indexes / "logs_00.sqlite.checked").exists())

    def test_conditional_download(self):
        path = str(self.indexes / "logs_00.sqlite")
        Path(path + ".etag").write_text('"tag"')
        with patch("urllib.request.urlopen", side_effect=HTTPError("https://x", 304, "", {}, None)) as get:
            self.assertFalse(historydb.download("https://x", path, None))
            self.assertEqual(get.call_args.args[0].get_header("If-none-match"), '"tag"')

    def test_history_expiry(self):
        now = weekly.last_friday(time.time()) + 2 * 86400
        with patch("pouncer.runhist.time.time", return_value=now):
            self.rh._learn("A|CQWW|CW", None)
            self.rh._learn("B|CQWW|CW", {"run": 5})
        self.assertFalse(self.rh._fresh("A|CQWW|CW", now + 86400))
        self.assertTrue(self.rh._fresh("B|CQWW|CW", now + 86400))
        self.assertFalse(self.rh._fresh("B|CQWW|CW", weekly.next_friday(now)))

    def test_migration_omits_warm_rows_and_old_misses(self):
        (self.root / "runhist5.json").write_text(json.dumps({
            "A|CQWW|CW": {"run": 1}, "B|CQWW|CW": None, "C|CQWW|CW": {"run": 2}}))
        path = self.root / "warm.sqlite"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE warm(call,contest,mode,run,hours,rec)")
        db.execute("INSERT INTO warm VALUES('A','CQWW','CW',30,1,0)")
        db.commit()
        db.close()
        with patch("pouncer.runhist.WORKERS", 0):
            rh = RunHistory(str(self.root), run_list=str(path))
        rh.flush()
        self.assertEqual(set(historydb.load(rh._file)), {"C|CQWW|CW"})
        self.assertEqual(rh.get("A", "CQWWCW", "CW")["run"], 30)
        rh.invalidate(clear=True)
        self.assertEqual(historydb.load(rh._file), {})
        self.assertEqual(rh.get("A", "CQWWCW", "CW")["run"], 30)

    def test_retention_and_active_log(self):
        path = self.root / "pouncer.log"
        path.write_text("2000-01-01 10:00:00 old\ntrace\n2099-01-01 20:00:00 keep\n")
        saved = self.root / "team-settings.jsonl"
        saved.write_text("preserve")
        handler = logging.FileHandler(path)
        self.addCleanup(handler.close)
        with patch.object(diag, "_handler", handler):
            logclean.clean(self.root, logclean.FILES.values())
            self.assertEqual(path.read_text(), "2099-01-01 20:00:00 keep\n")
            logclean.clean(self.root, logclean.FILES.values(), days=0)
            handler.emit(logging.makeLogRecord({"msg": "still logging"}))
            self.assertEqual(path.read_text().strip(), "still logging")
            self.assertEqual(saved.read_text(), "preserve")

    def test_running_across_friday_and_overdue_startup(self):
        friday = weekly.last_friday(time.time())
        weekly.write_stamp(self.job.sample_stamp, friday - 86400)
        self.job.stop = Mock()
        self.job.stop.is_set.side_effect = [False, False, True]
        with patch("pouncer.maintenance.time.time", side_effect=[friday - 5, friday + 5]), \
                patch.object(self.job, "sample") as sample, patch.object(logclean, "clean"):
            self.job._loop()
            sample.assert_called_once()
            self.job.stop.wait.assert_called_with(3600)
        self.job.stop.is_set.side_effect = [False, True]
        with patch.object(self.job, "sample") as sample, patch.object(logclean, "clean"):
            self.job._loop()
            sample.assert_called_once()

    def test_manual_refresh_rechecks_current_week_and_stales_history(self):
        self.rh.merge({"A|CQWW|CW": {"run": 5}})
        weekly.write_stamp(self.job.sample_stamp, time.time())
        self.job.refresh()
        self.assertEqual(self.fetch.call_count, 5)
        self.assertFalse(self.rh._fresh("A|CQWW|CW", time.time()))
        self.assertEqual(self.rh.get("A", "CQWWCW", "CW"), {"run": 5})
        self.assertEqual(self.rh._queue.qsize(), 1)

    def test_damaged_local_copy_cannot_use_etag(self):
        path = self.indexes / "logs_00.sqlite"
        path.write_bytes(b"truncated")
        Path(str(path) + ".etag").write_text('"old"')
        with patch("urllib.request.urlopen") as get:
            reply = get.return_value.__enter__.return_value
            reply.read.return_value = self.blob
            reply.headers = {}
            self.assertTrue(historydb.download("https://x", str(path), None))
            self.assertFalse(get.call_args.args[0].has_header("If-none-match"))
        self.assertEqual(path.read_bytes(), self.blob)

    def test_bad_warm_keys_do_not_replace_local_copy(self):
        path = self.root / "warm.sqlite"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE warm(call,contest,mode,run,hours,rec)")
        db.execute("INSERT INTO warm VALUES(NULL,'CQWW','CW',30,1,0)")
        db.commit()
        db.close()
        bad = path.read_bytes()
        path.write_bytes(b"original")
        with self.assertRaises(ValueError):
            historydb.download("x", str(path), lambda url: bad, warm=True)
        self.assertEqual(path.read_bytes(), b"original")

    def test_clear_while_bulk_request_in_flight(self):
        release = threading.Event()
        entered = threading.Event()
        def fetch(url):
            entered.set()
            release.wait(3)
            return b'{"OLD": 90}'
        self.rh._fetch = fetch
        self.rh.server = "http://isolated.invalid"
        self.rh.get("OLD", "CQWWCW", "CW")
        self.assertTrue(entered.wait(2))
        ready = self.rh._lists["CQWW", "CW"]
        self.rh.invalidate(clear=True)
        self.assertTrue(ready.is_set())
        self.assertFalse(self.rh._asked)
        self.assertFalse(self.rh._lists)
        release.set()
        # Exercise the late response synchronously too.
        self.rh._load_list("CQWW", "CW", ready, 0)
        self.assertFalse(self.rh.snapshot())

    def test_only_affected_shard_expires_and_misses_do_not_spread(self):
        self.rh._learn("A|CQWW|CW", {"run": 5})
        self.rh._learn("B|CQWW|CW", {"run": 6})
        self.rh._learn("C|CQWW|CW", None)
        name = shard_name("A")
        (self.indexes / name).write_bytes(self.blob)
        self.rh.index(name, force=True)
        self.assertEqual(len(self.rh.snapshot()), 2)
        self.fetch.return_value = shard(2026)
        self.rh.index(name, force=True)
        self.assertEqual(self.rh.snapshot(), {"B|CQWW|CW": {"run": 6}})
        self.rh.flush()

    def test_failed_index_refresh_still_permits_stale_read(self):
        self.fetch.side_effect = OSError("offline")
        for _ in range(2):
            rows = self.rh.index("logs_00.sqlite", "A")
            self.assertEqual(rows[0][2], 2025)
            self.assertTrue(self.rh._reading.stale)
        self.assertEqual(self.fetch.call_count, 2)  # gzip and plain, then backoff
        self.assertFalse((self.indexes / "logs_00.sqlite.checked").exists())

    def test_canceled_sample_never_records_a_success(self):
        self.job.cancel.set()
        self.job.sample()
        self.assertFalse(self.job.sample_stamp.exists())
        self.assertIn("stopped", self.job.message)

    def test_cleanup_ignores_unknown_rotations_and_continues_on_error(self):
        for name in ("published.log", "perf.csv", "perf.csv.3", "cwspeed.txt.1"):
            (self.root / name).write_text("data")
        original = Path.unlink
        def unlink(path):
            if path.name == "published.log":
                raise PermissionError("locked")
            original(path)
        with patch.object(Path, "unlink", unlink), self.assertRaisesRegex(OSError, "locked"):
            logclean.clean(self.root, logclean.FILES.values(), days=0)
        self.assertTrue((self.root / "perf.csv.3").exists())
        self.assertTrue((self.root / "cwspeed.txt.1").exists())
        self.assertFalse((self.root / "perf.csv").exists())

    def test_same_second_failed_refresh_reports_actual_attempt(self):
        from pouncer.scp import ScpList
        scp = self.job.app.scp = ScpList(str(self.root))
        self.job.history = None
        with patch.object(scp, "_conditional_get",
                          side_effect=[(304, b"", "", ""), OSError("offline")]):
            self.job.refresh()
            self.assertEqual(self.job.message, "Refresh complete.")
            self.job.refresh()
            self.assertIn("Failed checks: SCP", self.job.message)

    def test_compressed_shard_installs_readable_sqlite(self):
        self.fetch.return_value = gzip.compress(self.blob)
        self.assertTrue(self.rh.index("logs_ff.sqlite", force=True))
        self.assertEqual(self.fetch.call_count, 1)
        self.assertTrue(self.fetch.call_args.args[0].endswith("logs_ff.sqlite.gz"))
        self.assertEqual(self.rh.index("logs_ff.sqlite", "A")[0][2], 2025)
        self.assertEqual((self.indexes / "logs_ff.sqlite").read_bytes(), self.blob)

    def test_invalid_gzip_falls_back_to_plain_sqlite(self):
        for bad in (FileNotFoundError(), gzip.compress(self.blob)[:-6],
                    gzip.compress(b"not sqlite"), b"<html>"):
            with self.subTest(bad=type(bad)):
                self.fetch.reset_mock()
                self.fetch.side_effect = [bad, self.blob]
                self.assertFalse(self.rh.index("logs_00.sqlite", force=True))
                self.assertEqual([c.args[0].split("/")[-1] for c in self.fetch.call_args_list],
                                 ["logs_00.sqlite.gz", "logs_00.sqlite"])

    def test_changed_layout_does_not_trigger_full_scan(self):
        for path in self.indexes.glob("*.sqlite"):
            db = sqlite3.connect(path)
            db.execute("CREATE UNIQUE INDEX idx_path ON logs(path)")
            db.close()
        self.fetch.return_value = gzip.compress(self.blob)
        self.job.sample()
        self.assertEqual(self.fetch.call_count, 5)
        self.assertFalse(self.job.changed.exists())

    def test_gzip_and_plain_etags_are_independent(self):
        self.rh._download_fetch = None
        path = self.indexes / "logs_00.sqlite"
        old = Path(str(path) + ".etag")
        old.write_text('"plain"')
        with patch("urllib.request.urlopen") as get:
            reply = get.return_value.__enter__.return_value
            reply.read.return_value = gzip.compress(shard(2026))
            reply.headers = {"ETag": '"compact"'}
            self.assertTrue(self.rh.index(path.name, force=True))
            self.assertFalse(get.call_args.args[0].has_header("If-none-match"))
            self.assertFalse(old.exists())
            get.side_effect = HTTPError("https://x", 304, "", {}, None)
            self.assertFalse(self.rh.index(path.name, force=True))
            self.assertEqual(get.call_args.args[0].get_header("If-none-match"), '"compact"')

    def test_manual_retry_ignores_old_success_stamps(self):
        for i in range(3):
            weekly.write_stamp(self.indexes / f"logs_{i:02x}.sqlite.checked", time.time())
        self.fetch.side_effect = [OSError("offline")] * 6
        self.assertEqual(self.job.download_all(), 3)
        self.assertTrue(self.job.changed.exists())
        self.fetch.reset_mock()
        self.fetch.side_effect = None
        self.assertEqual(self.job.sample(), 0)
        self.assertEqual(self.fetch.call_count, 256)
        self.assertFalse(self.job.changed.exists())

    def test_retry_only_requests_failed_shard(self):
        def fail_one(url):
            if "logs_06.sqlite" in url:
                raise OSError("offline")
            return self.blob
        self.fetch.side_effect = fail_one
        self.assertEqual(self.job.download_all(), 1)
        self.assertEqual(self.job.changed.read_text(), "logs_06.sqlite")
        self.fetch.reset_mock()
        self.fetch.side_effect = None
        self.assertEqual(self.job.sample(), 0)
        self.fetch.assert_called_once_with(self.rh.base_url + "SH6/logs_06.sqlite.gz")

    def test_stop_prevents_second_request_after_gzip_failure(self):
        def stop(url):
            self.job.cancel.set()
            raise OSError("unavailable")
        self.fetch.side_effect = stop
        self.job.download_all()
        self.assertEqual(self.fetch.call_count, 1)
        self.assertFalse(self.job.changed.exists())

    def test_unusable_shards_fall_back_without_losing_cached_copy(self):
        for sql in ("DELETE FROM logs", "UPDATE logs SET path=NULL",
                    "UPDATE logs SET year='bad'"):
            with self.subTest(sql=sql):
                tmp = self.root / "bad.sqlite"
                tmp.write_bytes(self.blob)
                db = sqlite3.connect(tmp)
                db.execute(sql)
                db.commit()
                db.close()
                self.fetch.reset_mock()
                self.fetch.side_effect = [gzip.compress(tmp.read_bytes()), self.blob]
                self.assertFalse(self.rh.index("logs_00.sqlite", force=True))
                self.assertEqual(self.fetch.call_count, 2)
                self.assertEqual((self.indexes / "logs_00.sqlite").read_bytes(), self.blob)

    def test_shard_size_bound_applies_to_wire_plain_and_expanded_data(self):
        path = str(self.indexes / "logs_00.sqlite")
        with patch.object(historydb, "MAX_SHARD_BYTES", 1024):
            for data in (self.blob, gzip.compress(self.blob)):
                with self.assertRaisesRegex(ValueError, "Oversized"):
                    historydb.download("x", path, lambda url: data)
            with patch("urllib.request.urlopen") as get:
                reply = get.return_value.__enter__.return_value
                reply.read.return_value = b"x"*1025
                with self.assertRaisesRegex(ValueError, "Oversized"):
                    historydb.download("https://x", path, None)
                reply.read.assert_called_once_with(1025)

    def test_tied_log_selection_independent_of_row_order(self):
        from pouncer.runhist import pick_logs
        rows = [(f"{i}.log", "CQWW", 2025, "CW") for i in range(12)]
        self.assertEqual(pick_logs(rows, "CQWW", "CW", 2026),
                         pick_logs(rows[::-1], "CQWW", "CW", 2026))

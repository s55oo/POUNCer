"""Background maintenance and the Tools window. Only the Tk thread touches widgets."""
from __future__ import annotations

from contextlib import closing
import logging
import queue
import random
from pathlib import Path
import sqlite3
import threading
import time

from . import logclean, weekly
from .runhist import WARMUP_URL, WARMUP_SSB_URL

log = logging.getLogger(__name__)
WARM = (("CW", WARMUP_URL, "warm.sqlite", "warm-up.txt"),
        ("SSB", WARMUP_SSB_URL, "warm-ssb.sqlite", "warm-up-ssb.txt"))


def date(stamp):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(stamp)) if stamp else "—"


def built(path):
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            return dict(db.execute("SELECT key,value FROM info")).get("built", "")[:10]
    except sqlite3.Error:
        return "—"


class Maintenance:
    def __init__(self, app):
        self.app = app
        self.history = app.runhist
        self.folder = Path(app.cfg.run_history_dir or "cache")
        self.stop = threading.Event()
        self.window = None
        self.busy = False
        self.message = "Weekly checks are due Friday at 00:00 UTC."
        self.cancel = threading.Event()
        self.downloading = False
        self.sample_stamp = self.folder / "SH6" / "sample.checked"
        self.changed = self.folder / "SH6" / "sample.changed"
        self._job_lock = threading.Lock()

    def start(self):
        threading.Thread(target=self._loop, name="maintenance", daemon=True).start()

    def _loop(self):
        last_clean = None
        while not self.stop.is_set():
            try:
                if self.history and self.app.cfg.warmup:
                    self.history.warm_up()
                today = time.gmtime().tm_yday
                if today != last_clean:
                    logclean.clean(self.folder, logclean.FILES.values())
                    last_clean = today
            except Exception:
                log.exception("Scheduled maintenance failed")
            try:
                if self.history and (self.changed.exists() or
                        weekly.due(weekly.read_stamp(self.sample_stamp), time.time())):
                    if self._job_lock.acquire(blocking=False):
                        try:
                            self.busy = True
                            self.cancel.clear()
                            self.check_indexes()
                        finally:
                            self.busy = False
                            self._job_lock.release()
            except Exception:
                log.exception("SH6 sample failed")
            self.stop.wait(3600)

    def check_indexes(self, *, all_indexes=False):
        self.downloading = True
        try:
            return self.download_all() if all_indexes else self.sample()
        finally:
            self.downloading = False

    def _canceled(self):
        return self.cancel.is_set() or self.stop.is_set()

    def sample(self):
        """Compare up to five cached indexes. A missing file has no baseline."""
        if self.changed.exists():
            return self.download_all(resume=True)
        paths = sorted(self.sample_stamp.parent.glob("logs_??.sqlite"))
        failures = 0
        checked = set()
        for path in random.sample(paths, min(5, len(paths))):
            if self.stop.is_set() or self.cancel.is_set():
                break
            self.message = f"Checking SH6 sample {len(checked)+failures+1} of {min(5, len(paths))}"
            try:
                if self.history.index(path.name, force=True, canceled=self._canceled):
                    self.changed.touch()
                checked.add(path.name)
            except Exception as exc:
                if self._canceled():
                    break
                log.warning("SH6 sample %s: %s", path.name, exc)
                failures += 1
        if self.changed.exists():
            return self.download_all(skip=checked)
        if self.cancel.is_set():
            self.message = "SH6 sample stopped. Will retry at the next hourly check."
            return failures
        if not failures and not self.stop.is_set():
            weekly.write_stamp(self.sample_stamp, time.time())
        self.message = f"SH6 sample checked {len(checked)} · {failures} failed"
        return failures

    def refresh(self):
        failures = []
        for label, obj in (("CTY", getattr(self.app, "_cty_up", None)), ("SCP", self.app.scp)):
            if obj:
                self.message = f"Checking {label}…"
                if not obj.refresh():
                    failures.append(label)
        if self.history:
            if self.app.cfg.warmup:
                for args in WARM:
                    self.message = f"Checking warm {args[0]}…"
                    if not self.history._warm_one(*args, 0):
                        failures.append(args[0])
            self.history.refresh_on_demand()
            if self.check_indexes():
                failures.append("SH6")
        if failures:
            self.message = "Failed checks: " + ", ".join(failures)
        elif not self.history:
            self.message = "Refresh complete."

    def download_all(self, skip=(), resume=False):
        # Persist the outstanding names, since weekly check stamps can predate
        # this scan. An empty marker from an earlier version means start over.
        names = {f"logs_{i:02x}.sqlite" for i in range(256)}
        pending = names.difference(skip)
        if resume and self.changed.exists() and not weekly.due(self.changed.stat().st_mtime, time.time()):
            pending = names.intersection(self.changed.read_text(encoding="ascii").splitlines()) or names

        def checkpoint():
            self.changed.parent.mkdir(parents=True, exist_ok=True)
            part = self.changed.with_suffix(".part")
            part.write_text("\n".join(sorted(pending)), encoding="ascii")
            part.replace(self.changed)

        checkpoint()
        failed = consecutive = 0
        count = len(names) - len(pending)
        for name in sorted(pending):
            if self._canceled():
                break
            self.message = f"Checking SH6 index {count+1} of 256 · {failed} failed"
            try:
                self.history.index(name, force=True, canceled=self._canceled)
                pending.remove(name)
                consecutive = 0
            except Exception as exc:
                if self._canceled():
                    break
                log.warning("SH6 %s: %s", name, exc)
                failed += 1
                consecutive += 1
            count += 1
            if count % 16 == 0:
                checkpoint()
            if consecutive >= 3:
                break  # offline: resume on the next hourly check
        if not pending or self.cancel.is_set():
            self.changed.unlink(missing_ok=True)
            weekly.write_stamp(self.sample_stamp, time.time())
        else:
            checkpoint()
        self.message = f"SH6 checked {count} of 256 · {failed} failed"
        if self.cancel.is_set():
            self.message += " · stopped"
        return failed

    def inventory(self):
        for label, obj in (("Countries", getattr(self.app, "_cty_up", None)),
                           ("Master SCP", self.app.scp)):
            if obj:
                path = Path(obj.path)
                yield label, path, date(weekly.read_stamp(obj.check_path)), obj.status
        if self.history:
            if self.app.cfg.warmup:
                for kind, _, name, _ in WARM:
                    path = self.folder / name
                    yield "Warm " + kind, path, date(weekly.read_stamp(str(path) + ".checked")), (
                        "Built " + built(path) if path.exists() else "Missing")
            yield "Run history", self.folder / "runhist.sqlite", "—", "Supplementary results"
            paths = list((self.folder / "SH6").glob("logs_??.sqlite"))
            current = sum(not weekly.due(weekly.read_stamp(str(p) + ".checked"), time.time())
                          for p in paths)
            yield "SH6 indexes", paths, "On demand", f"{len(paths)}/256 local · {current} checked this week"
        for label, name in logclean.FILES.items():
            yield label, list(logclean.files(self.folder, name)), "—", "30-day retention"

    def show(self):
        import tkinter as tk
        from tkinter import messagebox, ttk

        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
        win = self.window = tk.Toplevel(self.app.root)
        win.title("Data & Maintenance")
        frame = ttk.Frame(win, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Contest databases and diagnostic logs").pack(anchor="w")
        tree = ttk.Treeview(frame, columns=("name", "size", "modified", "check", "status"),
                            show="headings", height=11)
        for col, title, width in zip(tree["columns"],
                                     ("Data", "Size", "Modified UTC", "Checked UTC", "Details"),
                                     (155, 90, 150, 150, 285)):
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor="e" if col == "size" else "w")
        tree.pack(fill="both", expand=True, pady=10)
        status = ttk.Label(frame, wraplength=800)
        status.pack(anchor="w")
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(12, 0))
        buttons = []

        def run(task, prompt=""):
            if self.busy or (prompt and not messagebox.askyesno(win.title(), prompt, parent=win)):
                return
            if not self._job_lock.acquire(blocking=False):
                return
            self.busy = True
            self.cancel.clear()
            self.message = "Working…"

            def worker():
                try:
                    task()
                except Exception as exc:
                    self.message = f"Maintenance failed: {exc}"
                    log.exception("Maintenance failed")
                finally:
                    self.busy = False
                    self._job_lock.release()
            threading.Thread(target=worker, daemon=True).start()

        def clean():
            names = [logclean.FILES[k] for k in tree.selection() if k in logclean.FILES]
            if tree.selection() and not names:
                self.message = "Select log rows, or clear the selection to clean all logs."
                tree.selection_remove(*tree.selection())
                return
            names = names or list(logclean.FILES.values())

            def remove():
                logclean.clean(self.folder, names, days=0)
                self.message = "Logs cleaned. Recording continues."
            run(remove, "Permanently clear these logs and their rotated copies?\n\n" +
                "\n".join(names))

        def clear():
            self.history.invalidate(clear=True)
            self.message = "Calculated history cleared. Warm lists and indexes retained."

        def button(label, command):
            b = ttk.Button(actions, text=label, command=command)
            b.pack(side="left", padx=(0, 6))
            buttons.append(b)

        button("Refresh now", lambda: run(self.refresh))
        if self.history:
            button("Download all SH6", lambda: run(lambda: self.check_indexes(all_indexes=True),
                   "Check all 256 indexes? About 48 MB compressed, or 400 MB with plain SQLite fallback."))
            button("Clear run history", lambda: run(clear,
                   "Clear calculated results? POUNCer will recalculate them on demand."))
        button("Clean logs…", clean)
        cancel = ttk.Button(actions, text="Stop download", command=self.cancel.set)
        cancel.pack(side="right")
        ttk.Label(frame, text="Select log rows to clean just those files. With no selection, "
                  "Clean logs covers all five diagnostic logs.").pack(anchor="w", pady=(10, 0))

        # Reading hundreds of timestamps can be slow on Windows or network drives.
        snapshots = queue.SimpleQueue()
        scanning = threading.Event()

        def scan():
            try:
                rows = []
                for label, paths, check, detail in self.inventory():
                    paths = paths if isinstance(paths, list) else [paths]
                    stats = [p.stat() for p in paths if p.is_file()]
                    size = sum(st.st_size for st in stats)
                    modified = max((st.st_mtime for st in stats), default=0)
                    rows.append((label, f"{size/1e6:.2f} MB", date(modified), check, detail))
                snapshots.put(rows)
            except OSError:
                pass  # rotation or replacement during the scan
            finally:
                scanning.clear()

        def poll():
            for b in buttons:
                b.configure(state="disabled" if self.busy else "normal")
            cancel.configure(state="normal" if self.downloading and not self.cancel.is_set()
                             else "disabled")
            notice = ("  •  Full SH6 check pending or in progress."
                      if self.history and self.changed.exists() else "")
            status.configure(text=self.message + notice)
            if not snapshots.empty():
                for values in snapshots.get():
                    label = values[0]
                    if tree.exists(label):
                        tree.item(label, values=values)
                    else:
                        tree.insert("", "end", iid=label, values=values)
            if not scanning.is_set() and time.monotonic() >= poll.next_scan:
                scanning.set()
                poll.next_scan = time.monotonic() + 3
                threading.Thread(target=scan, daemon=True).start()
            win.after(300, poll)
        poll.next_scan = 0
        poll()

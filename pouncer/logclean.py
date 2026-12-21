"""Limit cleanup to POUNCer's diagnostic files. Coordinate with active writers."""
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
import re
import threading
import tempfile

from . import diag

FILES = {"Application": "pouncer.log", "Published spots": "published.log",
         "Unpublished spots": "nonPublishedSpots.log", "Performance": "perf.csv",
         "CW diagnostics": "cwspeed.txt"}
_locks = {name: threading.RLock() for name in FILES.values()}
_timestamp = re.compile(rb"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")


def serialized(name):
    def decorate(func):
        @wraps(func)
        def write(*args, **kwargs):
            with _locks[name]:
                return func(*args, **kwargs)
        return write
    return decorate


def files(folder, name):
    if name not in _locks:
        raise ValueError("Unknown log")
    backups = {"pouncer.log": diag.LOG_BACKUPS, "cwspeed.txt": 0}.get(name, 1)
    for i in range(backups + 1):
        path = Path(folder, name + (f".{i}" if i else ""))
        if path.is_file() and not path.is_symlink():
            yield path


def _clean_file(path, handler, cutoff):
    active = handler and path.resolve() == Path(handler.baseFilename).resolve()
    if active:
        handler.flush()
    if cutoff is None:
        if active:
            with path.open("wb"):
                pass
        else:
            path.unlink()
        return
    data = path.read_bytes()
    keep = True
    lines = []
    for line in data.splitlines(keepends=True):
        if _timestamp.match(line):
            keep = line[:19] >= cutoff
        if keep:
            lines.append(line)
    if sum(map(len, lines)) == len(data):
        return
    if not lines and not active:
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        part = Path(tmp.name)
    try:
        part.write_bytes(b"".join(lines))
        if active and handler.stream:
            handler.stream.close()
            handler.stream = None
        try:
            part.replace(path)
        finally:
            if active:
                handler.stream = handler._open()
    finally:
        part.unlink(missing_ok=True)


def clean(folder, names, days=30):
    """days=0 is an explicit manual clean. Retain headers and multiline records."""
    errors = []
    for name in names:
        zone = timezone.utc if name in ("published.log", "nonPublishedSpots.log") else None
        cutoff = (datetime.now(zone) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S").encode()
        handler = diag._handler if name == diag.LOG_NAME else None
        with _locks[name]:
            if handler:
                handler.acquire()
            try:
                for path in files(folder, name):
                    try:
                        _clean_file(path, handler, cutoff if days else None)
                    except OSError as exc:
                        errors.append(f"{path.name}: {exc}")
            finally:
                if handler:
                    handler.release()
    if errors:
        raise OSError("Could not clean " + ", ".join(errors))

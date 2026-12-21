"""Local history persistence and validated downloads. No archive-side metadata required."""
from __future__ import annotations

from contextlib import closing
import gzip
import http.client
import io
import json
from itertools import zip_longest
import logging
import os
from pathlib import Path
import sqlite3
import urllib.error
import urllib.request
import zlib

MAX_SHARD_BYTES = 32 * 1024 * 1024


def load(path):
    if Path(path).exists():
        with closing(sqlite3.connect(path)) as db:
            return {k: (json.loads(v), stamp) for k, v, stamp in
                    db.execute("SELECT key,value,stamp FROM history")}
    legacy = Path(path).with_name("runhist5.json")
    if not legacy.exists():
        return {}
    # Legacy data has no reliable per-entry age. Recheck on first use.
    data = json.loads(legacy.read_text(encoding="utf8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid legacy run history")
    return {k: ({"run": v} if isinstance(v, int) else v, 0)
            for k, v in data.items() if k.count("|") == 2 and isinstance(v, (int, dict))
            and (isinstance(v, int) or isinstance(v.get("bands", {}), dict))}


def save(path, changes):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS history "
                   "(key TEXT PRIMARY KEY, value TEXT, stamp REAL)")
        db.executemany("DELETE FROM history WHERE key=?",
                       ((k,) for k, row in changes.items() if row is None))
        db.executemany("INSERT OR REPLACE INTO history VALUES(?,?,?)",
                       ((k, json.dumps(row[0]), row[1]) for k, row in changes.items()
                        if row is not None))


def validate(path, warm):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        sql = ("SELECT call,contest,mode,run,hours,rec FROM warm" if warm else
               "SELECT callsign,path,contest,year,mode FROM logs")
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("Failed SQLite integrity check")
        if not db.execute(sql + " LIMIT 1").fetchone():
            raise ValueError("Empty SQLite database")
        # The archive has historical records with missing year or mode.
        if not warm and db.execute("""SELECT 1 FROM logs WHERE
                typeof(path) != 'text' OR path = '' OR
                typeof(callsign) != 'text' OR callsign = '' OR
                typeof(year) NOT IN ('integer', 'null') OR
                typeof(mode) NOT IN ('text', 'null') OR
                typeof(contest) NOT IN ('text', 'null') LIMIT 1""").fetchone():
            raise ValueError("Invalid SH6 record")
        if warm:
            if db.execute("""SELECT 1 FROM warm WHERE
                    typeof(call) != 'text' OR call = '' OR
                    typeof(contest) != 'text' OR contest = '' OR
                    typeof(mode) != 'text' OR mode = '' LIMIT 1""").fetchone():
                raise ValueError("Invalid warm database key")
            if db.execute("PRAGMA table_info(info)").fetchone():
                db.execute("SELECT key,value FROM info LIMIT 1").fetchone()
            if "bands" in {r[1] for r in db.execute("PRAGMA table_info(warm)")}:
                for (bands,) in db.execute("SELECT DISTINCT bands FROM warm WHERE bands IS NOT NULL"):
                    if bands and (not isinstance(bands, str) or not isinstance(json.loads(bands), dict)):
                        raise ValueError("Invalid warm database bands")


def same_rows(first, second):
    """The compact shard omits idx_path and may use different row IDs."""
    sql = ("SELECT callsign,path,contest,year,mode FROM logs "
           "ORDER BY callsign,path,contest,year,mode")
    try:
        validate(first, False)
        with closing(sqlite3.connect(first.resolve().as_uri() + "?mode=ro", uri=True)) as left, \
                closing(sqlite3.connect(second.resolve().as_uri() + "?mode=ro", uri=True)) as right:
            return all(a == b for a, b in zip_longest(left.execute(sql), right.execute(sql)))
    except (sqlite3.Error, ValueError):
        return False


def download_shard(url, path, fetch, canceled=None):
    """Try the compact archive first. Both formats feed the same SQLite reader."""
    try:
        return download(url + ".gz", path, fetch)
    except (OSError, EOFError, http.client.HTTPException, zlib.error, ValueError, sqlite3.Error) as exc:
        if canceled and canceled():
            raise
        logging.getLogger(__name__).debug("Compressed shard unavailable, trying %s: %s", url, exc)
        return download(url, path, fetch)


def download(url, path, fetch, warm=False):
    """Return whether the installed data changed. Validators are per representation."""
    target = Path(path)
    raw_tag = Path(path + ".etag")
    gzip_tag = Path(path + ".gz.etag")
    tag = gzip_tag if url.endswith(".gz") else raw_tag
    etag = ""
    if fetch:
        data = fetch(url)
    else:
        headers = {"User-Agent": "POUNCer"}
        if target.exists() and tag.exists():
            try:
                validate(target, warm)
                headers["If-None-Match"] = tag.read_text(encoding="ascii").strip()
            except (OSError, sqlite3.Error, ValueError):
                pass  # a damaged copy needs a full response
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers),
                                        timeout=20) as response:
                data = response.read() if warm else response.read(MAX_SHARD_BYTES + 1)
                etag = response.headers.get("ETag", "")
        except urllib.error.HTTPError as exc:
            exc.close()
            if exc.code != 304 or "If-None-Match" not in headers:
                raise
            return False
    if not warm and len(data) > MAX_SHARD_BYTES:
        raise ValueError("Oversized SH6 response")
    if not warm and data.startswith(b"\x1f\x8b"):
        # Some mirrors already decode gzip. Only inflate when the magic bytes remain.
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data = stream.read(MAX_SHARD_BYTES + 1)
        if len(data) > MAX_SHARD_BYTES:
            raise ValueError("Oversized SH6 shard")
    if not data.startswith(b"SQLite format 3\0"):
        raise ValueError("Invalid SQLite download")
    target.parent.mkdir(parents=True, exist_ok=True)
    part = Path(path + ".part")
    try:
        part.write_bytes(data)
        validate(part, warm)
        changed = not target.exists() or target.stat().st_size != len(data) or target.read_bytes() != data
        if changed and not warm and target.exists() and same_rows(target, part):
            changed = False
        tag.unlink(missing_ok=True)
        if changed:
            # Neither representation's previous validator describes the new rows.
            if not warm:
                (raw_tag if tag == gzip_tag else gzip_tag).unlink(missing_ok=True)
            os.replace(part, target)
        if etag:
            try:
                tag.write_text(etag, encoding="ascii")
            except OSError:
                pass  # valid replacement, retry without an ETag next time
        return changed
    finally:
        part.unlink(missing_ok=True)

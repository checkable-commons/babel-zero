#!/usr/bin/env python3
"""Babel-Zero Target Adapter: SQLite C datetime() / strftime() / unixepoch()."""
import datetime
import json
import sqlite3
import sys


def get_meta():
    return {
        "engine_id": "sqlite_datetime",
        "name": "SQLite datetime/unixepoch",
        "ecosystem": "C / SQLite",
        "version": f"SQLite {sqlite3.sqlite_version}",
        "api": "SELECT datetime(s), strftime('%Y-%m-%dT%H:%M:%fZ', s), unixepoch(s, 'subsec')",
        "claimed_specs": ["iso8601_subset", "sqlite"],
        "supports_rfc9557": False,
        "notes": "SQLite C date/time functions; converts offsets to UTC internally and supports millisecond precision.",
    }


def parse_one(conn: sqlite3.Connection, s: str) -> dict:
    # SQLite treats NUL bytes inside C strings as terminator; detect before passing to C
    if "\x00" in s:
        return {
            "status": "err",
            "epoch_ns": None,
            "utc_iso": None,
            "local_ymd": None,
            "utc_ymd": None,
            "offset_seconds": None,
            "offset_kind": None,
            "tz_annotation": None,
            "raw": None,
            "error": "ValueError: embedded NUL character rejected by Python sqlite3 binding",
        }
    try:
        dt_str, iso_ms, epoch_sec_sub = conn.execute(
            "SELECT datetime(?), strftime('%Y-%m-%dT%H:%M:%fZ', ?), unixepoch(?, 'subsec')",
            (s, s, s),
        ).fetchone()
    except Exception as exc:
        return {
            "status": "err",
            "epoch_ns": None,
            "utc_iso": None,
            "local_ymd": None,
            "utc_ymd": None,
            "offset_seconds": None,
            "offset_kind": None,
            "tz_annotation": None,
            "raw": None,
            "error": f"{type(exc).__name__}: {exc}",
        }

    if dt_str is None and iso_ms is None and epoch_sec_sub is None:
        return {
            "status": "err",
            "epoch_ns": None,
            "utc_iso": None,
            "local_ymd": None,
            "utc_ymd": None,
            "offset_seconds": None,
            "offset_kind": None,
            "tz_annotation": None,
            "raw": None,
            "error": "SQLite returned NULL (unparseable)",
        }

    # Compute exact integer nanoseconds from SQLite's exact millisecond string or unixepoch
    epoch_ns = None
    utc_ymd = None
    utc_iso = None
    if iso_ms:
        # iso_ms looks like YYYY-MM-DDTHH:MM:SS.SSSZ (note: SQLite can output 24:00:00.000Z!)
        utc_ymd = iso_ms[:10]
        utc_iso = iso_ms[:-1] + "000000Z" if iso_ms.endswith("Z") else iso_ms
        if epoch_sec_sub is not None:
            # SQLite unixepoch(..., 'subsec') returns float seconds with ms precision; round to ms
            ms_total = round(epoch_sec_sub * 1000)
            epoch_ns = str(ms_total * 1_000_000)
    elif epoch_sec_sub is not None:
        ms_total = round(epoch_sec_sub * 1000)
        epoch_ns = str(ms_total * 1_000_000)

    # SQLite always assumes UTC if no offset is given (it does not distinguish floating vs Z)
    return {
        "status": "ok",
        "epoch_ns": epoch_ns,
        "utc_iso": utc_iso,
        "local_ymd": utc_ymd,
        "utc_ymd": utc_ymd,
        "offset_seconds": 0,
        "offset_kind": "normalized_to_utc",
        "tz_annotation": None,
        "raw": f"datetime={dt_str} | strftime={iso_ms} | unixepoch={epoch_sec_sub}",
        "error": None,
    }


def main():
    if "--meta" in sys.argv:
        print(json.dumps(get_meta(), ensure_ascii=False))
        return
    conn = sqlite3.connect(":memory:")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        res = parse_one(conn, req["input"])
        res["id"] = req["id"]
        print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

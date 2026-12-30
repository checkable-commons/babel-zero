#!/usr/bin/env python3
"""Babel-Zero Target Adapter: Python stdlib datetime.fromisoformat."""
import datetime
import json
import sys


def get_meta():
    return {
        "engine_id": "python_fromisoformat",
        "name": "Python datetime.fromisoformat",
        "ecosystem": "Python",
        "version": f"CPython {sys.version.split()[0]}",
        "api": "datetime.datetime.fromisoformat(s)",
        "claimed_specs": ["iso8601", "rfc3339_subset"],
        "supports_rfc9557": False,
        "notes": "Python 3.11+ extended fromisoformat; claims almost full ISO 8601 support.",
    }


def _epoch_ns_to_utc_fields(epoch_ns: int) -> tuple[str, str]:
    """Convert any integer epoch_ns (including year 0000 or 10000) to (utc_ymd, utc_iso) without Python MINYEAR/MAXYEAR limits."""
    total_sec, sub_ns = divmod(epoch_ns, 1_000_000_000)
    days, rem_sec = divmod(total_sec, 86400)
    hour, rem_sec = divmod(rem_sec, 3600)
    minute, second = divmod(rem_sec, 60)
    # Howard Hinnant civil_from_days algorithm (exact proleptic Gregorian for all years!)
    z = days + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    if m <= 2:
        y += 1
    if y < 0:
        y_str = f"-{-y:06d}"
    elif y > 9999:
        y_str = f"+{y:06d}"
    else:
        y_str = f"{y:04d}"
    utc_ymd = f"{y_str}-{m:02d}-{d:02d}"
    utc_iso = f"{utc_ymd}T{hour:02d}:{minute:02d}:{second:02d}.{sub_ns:09d}Z"
    return utc_ymd, utc_iso


def parse_one(s: str) -> dict:
    try:
        dt = datetime.datetime.fromisoformat(s)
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

    local_ymd = f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}"
    if dt.tzinfo is None:
        return {
            "status": "ok",
            "epoch_ns": None,
            "utc_iso": None,
            "local_ymd": local_ymd,
            "utc_ymd": None,
            "offset_seconds": None,
            "offset_kind": "floating",
            "tz_annotation": None,
            "raw": dt.isoformat(),
            "error": None,
        }

    off = dt.utcoffset()
    off_sec = int(off.total_seconds()) if off is not None else 0
    if off_sec == 0:
        if s.endswith(("Z", "z")):
            offset_kind = "utc_z_normalized"
        elif "-00:00" in s or "-0000" in s:
            offset_kind = "normalized_to_utc"
        else:
            offset_kind = "explicit"
    else:
        offset_kind = "explicit"

    # Compute exact epoch_ns mathematically (never overflows Python's 0001..9999 astimezone range!)
    naive_epoch = datetime.datetime(1970, 1, 1)
    naive_dt = dt.replace(tzinfo=None)
    delta = (naive_dt - naive_epoch) - (off if off is not None else datetime.timedelta(0))
    total_us = (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
    epoch_ns = total_us * 1000
    utc_ymd, utc_iso = _epoch_ns_to_utc_fields(epoch_ns)

    raw_str = dt.isoformat()
    try:
        _ = dt.astimezone(datetime.timezone.utc)
    except OverflowError:
        raw_str += " [note: astimezone(UTC) raises OverflowError]"

    return {
        "status": "ok",
        "epoch_ns": str(epoch_ns),
        "utc_iso": utc_iso,
        "local_ymd": local_ymd,
        "utc_ymd": utc_ymd,
        "offset_seconds": off_sec,
        "offset_kind": offset_kind,
        "tz_annotation": None,
        "raw": raw_str,
        "error": None,
    }


def main():
    if "--meta" in sys.argv:
        print(json.dumps(get_meta(), ensure_ascii=False))
        return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        res = parse_one(req["input"])
        res["id"] = req["id"]
        print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

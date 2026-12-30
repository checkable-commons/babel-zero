#!/usr/bin/env python3
"""Babel-Zero Target Adapter: Python ecosystem production parsers (pydantic/speedate, dateutil, pandas)."""
import datetime
import json
import sys


def get_mode():
    if "--mode" in sys.argv:
        idx = sys.argv.index("--mode")
        if idx + 1 < len(sys.argv):
            return sys.argv[idx + 1]
    return "pydantic"


def get_meta(mode: str):
    if mode == "pydantic":
        import pydantic
        import pydantic_core
        return {
            "engine_id": "pydantic_speedate",
            "name": "Pydantic v2 (Rust speedate)",
            "ecosystem": "Python / Rust",
            "version": f"pydantic {pydantic.__version__} (pydantic_core {pydantic_core.__version__})",
            "api": "TypeAdapter(datetime.datetime).validate_python(s)",
            "claimed_specs": ["iso8601", "rfc3339"],
            "supports_rfc9557": False,
            "notes": "Rust-backed speedate parser powering FastAPI and Pydantic v2 validation.",
        }
    if mode == "dateutil":
        import dateutil
        return {
            "engine_id": "dateutil_isoparse",
            "name": "python-dateutil isoparse",
            "ecosystem": "Python",
            "version": f"python-dateutil {dateutil.__version__}",
            "api": "dateutil.parser.isoparse(s)",
            "claimed_specs": ["iso8601", "rfc3339_subset"],
            "supports_rfc9557": False,
            "notes": "Widely deployed Python ISO 8601 parser.",
        }
    if mode == "pandas":
        import pandas as pd
        return {
            "engine_id": "pandas_timestamp",
            "name": "pandas Timestamp",
            "ecosystem": "Python / Cython",
            "version": f"pandas {pd.__version__}",
            "api": "pandas.Timestamp(s)",
            "claimed_specs": ["iso8601_subset", "pandas"],
            "supports_rfc9557": False,
            "notes": "Data-science / analytics timestamp parser (nanosecond/microsecond resolution).",
        }
    raise ValueError(f"Unknown mode: {mode}")


def err_res(exc: Exception) -> dict:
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


def _epoch_ns_to_utc_fields(epoch_ns: int) -> tuple[str, str]:
    total_sec, sub_ns = divmod(epoch_ns, 1_000_000_000)
    days, rem_sec = divmod(total_sec, 86400)
    hour, rem_sec = divmod(rem_sec, 3600)
    minute, second = divmod(rem_sec, 60)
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
    y_str = f"-{-y:06d}" if y < 0 else (f"+{y:06d}" if y > 9999 else f"{y:04d}")
    utc_ymd = f"{y_str}-{m:02d}-{d:02d}"
    utc_iso = f"{utc_ymd}T{hour:02d}:{minute:02d}:{second:02d}.{sub_ns:09d}Z"
    return utc_ymd, utc_iso


def format_py_dt(dt: datetime.datetime, raw_input: str) -> dict:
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
    if off_sec == 0 and raw_input.endswith(("Z", "z")):
        off_kind = "utc_z_normalized"
    elif off_sec == 0 and "-00:00" in raw_input:
        off_kind = "normalized_to_utc"
    else:
        off_kind = "explicit"
    naive_epoch = datetime.datetime(1970, 1, 1)
    delta = (dt.replace(tzinfo=None) - naive_epoch) - (off if off is not None else datetime.timedelta(0))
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
        "offset_kind": off_kind,
        "tz_annotation": None,
        "raw": raw_str,
        "error": None,
    }


def format_pandas_ts(ts, raw_input: str) -> dict:
    import pandas as pd
    if pd.isna(ts):
        return err_res(ValueError("Parsed as NaT"))
    local_ymd = f"{ts.year:04d}-{ts.month:02d}-{ts.day:02d}"
    if ts.tzinfo is None:
        return {
            "status": "ok",
            "epoch_ns": None,
            "utc_iso": None,
            "local_ymd": local_ymd,
            "utc_ymd": None,
            "offset_seconds": None,
            "offset_kind": "floating",
            "tz_annotation": None,
            "raw": ts.isoformat(),
            "error": None,
        }
    off = ts.utcoffset()
    off_sec = int(off.total_seconds()) if off is not None else 0
    utc_ts = ts.tz_convert("UTC")
    # Convert to nanosecond precision cleanly without overflowing
    try:
        ns_ts = utc_ts.as_unit("ns")
        epoch_ns = int(ns_ts.value)
        sub_ns = int(utc_ts.microsecond) * 1000 + int(getattr(utc_ts, "nanosecond", 0))
    except Exception:
        epoch_ref = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
        py_dt = utc_ts.to_pydatetime()
        delta = py_dt - epoch_ref
        sub_ns = int(utc_ts.microsecond) * 1000 + int(getattr(utc_ts, "nanosecond", 0))
        epoch_ns = (delta.days * 86400 + delta.seconds) * 1_000_000_000 + sub_ns
    utc_ymd = f"{utc_ts.year:04d}-{utc_ts.month:02d}-{utc_ts.day:02d}"
    utc_iso = (
        f"{utc_ts.year:04d}-{utc_ts.month:02d}-{utc_ts.day:02d}"
        f"T{utc_ts.hour:02d}:{utc_ts.minute:02d}:{utc_ts.second:02d}"
        f".{sub_ns:09d}Z"
    )
    if off_sec == 0 and raw_input.endswith(("Z", "z")):
        off_kind = "utc_z_normalized"
    elif off_sec == 0 and "-00:00" in raw_input:
        off_kind = "normalized_to_utc"
    else:
        off_kind = "explicit"
    return {
        "status": "ok",
        "epoch_ns": str(epoch_ns),
        "utc_iso": utc_iso,
        "local_ymd": local_ymd,
        "utc_ymd": utc_ymd,
        "offset_seconds": off_sec,
        "offset_kind": off_kind,
        "tz_annotation": None,
        "raw": ts.isoformat(),
        "error": None,
    }


def main():
    mode = get_mode()
    if "--meta" in sys.argv:
        print(json.dumps(get_meta(mode), ensure_ascii=False))
        return

    if mode == "pydantic":
        from pydantic import TypeAdapter
        adapter = TypeAdapter(datetime.datetime)
        def parse_fn(s: str):
            dt = adapter.validate_python(s)
            return format_py_dt(dt, s)
    elif mode == "dateutil":
        from dateutil.parser import isoparse
        def parse_fn(s: str):
            dt = isoparse(s)
            return format_py_dt(dt, s)
    elif mode == "pandas":
        import pandas as pd
        def parse_fn(s: str):
            ts = pd.Timestamp(s)
            return format_pandas_ts(ts, s)
    else:
        raise ValueError(f"Unknown mode: {mode}")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        try:
            res = parse_fn(req["input"])
        except Exception as exc:
            res = err_res(exc)
        res["id"] = req["id"]
        print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

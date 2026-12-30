"""Option-B Safety & Disclosure Triage Gate.

Strictly quarantines any input that triggers a runtime crash, panic, timeout,
resource anomaly, or security-sensitive indicator into gitignored `quarantine/`.
Only verified `public_safe` specification conformance findings may pass to `data/`.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

CRASH_KEYWORDS = (
    "segmentation fault",
    "sigsegv",
    "sigabrt",
    "access violation",
    "stack overflow",
    "panicked at",
    "thread 'main' panicked",
    "out of memory",
    "fatal error",
    "assertion failed",
    "timeout",
)

# Threshold per batch/vector latency anomaly (ms)
MAX_SAFE_SINGLE_VECTOR_MS = 2000.0


def inspect_vector_safety(
    vector_id: str,
    raw_input: str,
    engine_outputs: dict[str, dict[str, Any]],
    elapsed_ms_by_engine: dict[str, float] | None = None,
) -> tuple[bool, list[str]]:
    """Return (is_public_safe, reasons). Fails closed on any crash/panic/DoS indicator."""
    reasons: list[str] = []

    for eng_id, out in engine_outputs.items():
        status = out.get("status")
        if status not in ("ok", "err"):
            reasons.append(f"{eng_id}: non-standard status '{status}'")
        err_text = (out.get("error") or "").lower()
        for kw in CRASH_KEYWORDS:
            if kw in err_text:
                reasons.append(f"{eng_id}: error matched safety keyword '{kw}'")
        raw_text = (out.get("raw") or "").lower()
        for kw in CRASH_KEYWORDS:
            if kw in raw_text:
                reasons.append(f"{eng_id}: output matched safety keyword '{kw}'")
        if elapsed_ms_by_engine and eng_id in elapsed_ms_by_engine:
            if elapsed_ms_by_engine[eng_id] > MAX_SAFE_SINGLE_VECTOR_MS:
                reasons.append(
                    f"{eng_id}: latency anomaly ({elapsed_ms_by_engine[eng_id]:.1f}ms > {MAX_SAFE_SINGLE_VECTOR_MS}ms)"
                )

    return (len(reasons) == 0, reasons)


def write_quarantine_record(
    quarantine_dir: Path,
    vector_id: str,
    raw_input: str,
    reasons: list[str],
    engine_outputs: dict[str, dict[str, Any]],
) -> Path:
    """Seal a flagged finding strictly inside local gitignored `quarantine/`."""
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = quarantine_dir / f"{ts}_{vector_id}.json"
    record = {
        "quarantined_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "policy": "Option-B Strict Conservative Gate",
        "vector_id": vector_id,
        "input": raw_input,
        "reasons": reasons,
        "engine_outputs": engine_outputs,
    }
    out_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path

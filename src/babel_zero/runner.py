"""Batch differential runner across all real local production parser adapters."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from .classify import classify_vector
from .triage import inspect_vector_safety, write_quarantine_record

ROOT = Path(__file__).resolve().parents[2]
RUST_BIN = ROOT / "targets" / "rust_harness" / "target" / "release" / "babel_zero_rust_harness.exe"
CARGO_LOCK = ROOT / "targets" / "rust_harness" / "Cargo.lock"


def _read_cargo_lock_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    if not CARGO_LOCK.exists():
        return versions
    text = CARGO_LOCK.read_text(encoding="utf-8")
    for block in text.split("[[package]]")[1:]:
        name_m = re.search(r'^name\s*=\s*"([^"]+)"', block, re.M)
        ver_m = re.search(r'^version\s*=\s*"([^"]+)"', block, re.M)
        if name_m and ver_m and name_m.group(1) in ("chrono", "time", "jiff", "ixdtf"):
            versions[name_m.group(1)] = ver_m.group(1)
    return versions


def discover_adapters() -> list[dict[str, Any]]:
    """Return the ordered list of real local production parser commands."""
    py = sys.executable
    adapters: list[dict[str, Any]] = [
        {
            "engine_id": "python_fromisoformat",
            "cmd": [py, "-B", str(ROOT / "targets" / "python_fromisoformat.py")],
        },
        {
            "engine_id": "pydantic_speedate",
            "cmd": [py, "-B", str(ROOT / "targets" / "python_libs.py"), "--mode", "pydantic"],
        },
        {
            "engine_id": "dateutil_isoparse",
            "cmd": [py, "-B", str(ROOT / "targets" / "python_libs.py"), "--mode", "dateutil"],
        },
        {
            "engine_id": "pandas_timestamp",
            "cmd": [py, "-B", str(ROOT / "targets" / "python_libs.py"), "--mode", "pandas"],
        },
        {
            "engine_id": "sqlite_datetime",
            "cmd": [py, "-B", str(ROOT / "targets" / "python_sqlite.py")],
        },
        {
            "engine_id": "node_date",
            "cmd": ["node", str(ROOT / "targets" / "node_datetime.mjs"), "--mode", "date"],
        },
        {
            "engine_id": "node_temporal_instant",
            "cmd": [
                "node",
                "--harmony-temporal",
                str(ROOT / "targets" / "node_datetime.mjs"),
                "--mode",
                "temporal_instant",
            ],
        },
        {
            "engine_id": "node_temporal_zdt",
            "cmd": [
                "node",
                "--harmony-temporal",
                str(ROOT / "targets" / "node_datetime.mjs"),
                "--mode",
                "temporal_zdt",
            ],
        },
        {
            "engine_id": "dotnet_datetimeoffset",
            "cmd": ["pwsh", "-NoProfile", "-File", str(ROOT / "targets" / "dotnet_datetime.ps1"), "-Mode", "dto"],
        },
        {
            "engine_id": "dotnet_stj",
            "cmd": ["pwsh", "-NoProfile", "-File", str(ROOT / "targets" / "dotnet_datetime.ps1"), "-Mode", "stj"],
        },
        {
            "engine_id": "dotnet_xmlconvert",
            "cmd": ["pwsh", "-NoProfile", "-File", str(ROOT / "targets" / "dotnet_datetime.ps1"), "-Mode", "xml"],
        },
    ]

    if RUST_BIN.exists():
        for mode, eid in [
            ("chrono", "rust_chrono"),
            ("time", "rust_time"),
            ("jiff_ts", "rust_jiff_ts"),
            ("jiff_zoned", "rust_jiff_zoned"),
        ]:
            adapters.append(
                {
                    "engine_id": eid,
                    "cmd": [str(RUST_BIN), "--mode", mode],
                }
            )
    return adapters


def _query_meta(adapter: dict[str, Any], lock_versions: dict[str, str]) -> dict[str, Any]:
    cmd = adapter["cmd"] + (["-Meta"] if adapter["cmd"][0] == "pwsh" else ["--meta"])
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Meta query failed for {adapter['engine_id']}: {proc.stderr.strip()}")
    meta = json.loads(proc.stdout.strip().lstrip("\ufeff"))
    eid = meta["engine_id"]
    if eid == "rust_chrono" and "chrono" in lock_versions:
        meta["version"] = f"chrono {lock_versions['chrono']} (Rust)"
    elif eid == "rust_time" and "time" in lock_versions:
        meta["version"] = f"time {lock_versions['time']} (Rust)"
    elif eid in ("rust_jiff_ts", "rust_jiff_zoned") and "jiff" in lock_versions:
        meta["version"] = f"jiff {lock_versions['jiff']} (Rust)"
    return meta


def _run_batch(adapter: dict[str, Any], vectors: list[dict[str, Any]], timeout_sec: int = 30) -> tuple[str, dict[str, dict[str, Any]], float]:
    """Run all vectors through a single adapter process in one fast JSONL batch."""
    eid = adapter["engine_id"]
    payload = "\n".join(json.dumps({"id": v["id"], "input": v["input"]}, ensure_ascii=False) for v in vectors) + "\n"
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            adapter["cmd"],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
    except subprocess.TimeoutExpired:
        elapsed_ms = timeout_sec * 1000.0
        results = {
            v["id"]: {
                "id": v["id"],
                "status": "crash",
                "epoch_ns": None,
                "utc_iso": None,
                "local_ymd": None,
                "utc_ymd": None,
                "offset_seconds": None,
                "offset_kind": None,
                "tz_annotation": None,
                "raw": None,
                "error": f"TimeoutExpired: adapter exceeded {timeout_sec}s",
            }
            for v in vectors
        }
        return eid, results, elapsed_ms

    results: dict[str, dict[str, Any]] = {}
    if proc.returncode != 0:
        # If a multi-vector batch crashed, isolate per vector so only the culprit is quarantined!
        if len(vectors) > 1:
            total_ms = 0.0
            for single in vectors:
                _, s_res, s_ms = _run_batch(adapter, [single], timeout_sec=10)
                results.update(s_res)
                total_ms += s_ms
            return eid, results, total_ms
        err_msg = f"NonZeroExit({proc.returncode}): {proc.stderr.strip()[:400]}"
        for v in vectors:
            results[v["id"]] = {
                "id": v["id"],
                "status": "crash",
                "epoch_ns": None,
                "utc_iso": None,
                "local_ymd": None,
                "utc_ymd": None,
                "offset_seconds": None,
                "offset_kind": None,
                "tz_annotation": None,
                "raw": None,
                "error": err_msg,
            }
        return eid, results, elapsed_ms

    for line in proc.stdout.splitlines():
        line = line.strip().lstrip("\ufeff")
        if not line:
            continue
        obj = json.loads(line)
        vid = obj["id"]
        results[vid] = obj

    for v in vectors:
        if v["id"] not in results:
            results[v["id"]] = {
                "id": v["id"],
                "status": "crash",
                "epoch_ns": None,
                "utc_iso": None,
                "local_ymd": None,
                "utc_ymd": None,
                "offset_seconds": None,
                "offset_kind": None,
                "tz_annotation": None,
                "raw": None,
                "error": "Missing output line from adapter (possible silent exit/crash)",
            }
    return eid, results, elapsed_ms


def run_differential_suite(
    vectors: list[dict[str, Any]],
    selected_engines: list[str] | None = None,
    quarantine_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute all real adapters in parallel, enforce Option-B Safety Gate, and classify divergences."""
    lock_versions = _read_cargo_lock_versions()
    adapters = discover_adapters()
    if selected_engines:
        adapters = [a for a in adapters if a["engine_id"] in selected_engines]

    engines_meta: dict[str, dict[str, Any]] = {}
    batch_results: dict[str, dict[str, dict[str, Any]]] = {}
    batch_elapsed_ms: dict[str, float] = {}

    with ThreadPoolExecutor(max_workers=min(8, max(1, len(adapters)))) as pool:
        meta_futs = {pool.submit(_query_meta, a, lock_versions): a["engine_id"] for a in adapters}
        for fut in as_completed(meta_futs):
            meta = fut.result()
            engines_meta[meta["engine_id"]] = meta

        run_futs = {pool.submit(_run_batch, a, vectors): a["engine_id"] for a in adapters}
        for fut in as_completed(run_futs):
            eid, res_map, elapsed_ms = fut.result()
            batch_results[eid] = res_map
            batch_elapsed_ms[eid] = elapsed_ms

    ordered_eids = [a["engine_id"] for a in adapters if a["engine_id"] in engines_meta]
    q_dir = quarantine_dir or (ROOT / "quarantine")

    public_rows: list[dict[str, Any]] = []
    quarantined_count = 0
    quarantined_ids: list[str] = []

    for vec in vectors:
        vid = vec["id"]
        eng_outs = {eid: batch_results[eid][vid] for eid in ordered_eids}
        # Per-vector conservative latency estimate only if whole batch exceeded extreme bound
        per_vec_ms = {
            eid: batch_elapsed_ms[eid] / max(1, len(vectors))
            for eid in ordered_eids
        }
        is_safe, safety_reasons = inspect_vector_safety(vid, vec["input"], eng_outs, per_vec_ms)
        if not is_safe:
            write_quarantine_record(q_dir, vid, vec["input"], safety_reasons, eng_outs)
            quarantined_count += 1
            quarantined_ids.append(vid)
            continue

        classification = classify_vector(vec, eng_outs, engines_meta)
        public_rows.append(
            {
                "id": vid,
                "category": vec.get("category", "uncategorized"),
                "clause_id": vec.get("clause_id", ""),
                "input": vec["input"],
                "input_hex": vec["input"].encode("utf-8").hex(),
                "expected": vec.get("expected", {}),
                "title_en": vec.get("title_en", vid),
                "title_zh": vec.get("title_zh", vid),
                "why_en": vec.get("why_en", ""),
                "why_zh": vec.get("why_zh", ""),
                "classification": classification,
                "results": eng_outs,
            }
        )

    severity_counts: dict[str, int] = {}
    for row in public_rows:
        sev = row["classification"]["severity"]
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

    # Host timezone offset only (neutral format; never leaks OS locale string)
    local_off = datetime.datetime.now().astimezone().utcoffset()
    host_utc_offset_sec = int(local_off.total_seconds()) if local_off else 0
    off_sign = "+" if host_utc_offset_sec >= 0 else "-"
    off_abs = abs(host_utc_offset_sec)
    host_tz_neutral = f"UTC{off_sign}{off_abs // 3600:02d}:{(off_abs % 3600) // 60:02d}"

    return {
        "schema_version": "1.0",
        "project": "Babel-Zero",
        "slice": "001-internet-timestamps",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host_context": {
            "platform": sys.platform,
            "host_tz_name": host_tz_neutral,
            "host_utc_offset_seconds": host_utc_offset_sec,
            "note": "Host local timezone offset affects only unqualified/floating timestamps (e.g. TS-037) in parsers that default to OS local time (Node Date, .NET DateTimeOffset).",
        },
        "north_star": {
            "external_confirmed_fixes": 0,
            "status_note": "Honest baseline before external upstream confirmation.",
        },
        "safety_gate": {
            "policy": "Option-B Strict Conservative Gate",
            "total_evaluated": len(vectors),
            "public_safe_count": len(public_rows),
            "quarantined_count": quarantined_count,
            "quarantined_vectors_leaked": 0,
        },
        "engines": [engines_meta[eid] for eid in ordered_eids],
        "engine_batch_ms": {eid: round(batch_elapsed_ms[eid], 1) for eid in ordered_eids},
        "summary": {
            "engine_count": len(ordered_eids),
            "vector_count": len(public_rows),
            "severity_counts": severity_counts,
        },
        "rows": public_rows,
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

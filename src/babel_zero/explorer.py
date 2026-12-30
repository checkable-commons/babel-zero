"""Deterministic mutation explorer & delta-minimizer for timestamp differentials.

Probes systematic boundary sweeps (fractional precision rounding thresholds,
arbitrary separator characters, offset bounds from -24:00 to +24:00, calendar
rollovers, leap seconds, RFC 9557 IXDTF critical flags & experimental keys)
and automatically shrinks each discovered signature to a minimal counterexample.
"""
from __future__ import annotations

import json
from typing import Any

from .runner import run_differential_suite


def generate_exploration_candidates() -> list[dict[str, Any]]:
    """Generate deterministic mutation candidates around RFC 3339 & RFC 9557 boundaries."""
    candidates: list[dict[str, Any]] = []
    idx = 0

    def add(cat: str, clause: str, inp: str, note: str):
        nonlocal idx
        idx += 1
        candidates.append(
            {
                "id": f"EXP-{idx:03d}",
                "category": cat,
                "clause_id": clause,
                "input": inp,
                "expected": {"rfc3339": "probe"},
                "title_en": note,
                "title_zh": note,
                "why_en": f"Deterministic mutation probe: {note}",
                "why_zh": f"确定性变异探针：{note}",
            }
        )

    # 1. Exact fractional rounding threshold sweep across year boundary (1 to 15 digits of 9s + 5 boundary)
    for n in range(1, 16):
        add("explore_precision", "RFC3339-5.6-SECFRAC", f"2026-12-31T23:59:59.{'9' * n}Z", f"{n}-digit .9...9 year boundary")
    for frac in ["99999994", "99999995", "99999996", "9999994", "9999995", "9999996", "9994", "9995", "9996"]:
        add("explore_precision", "RFC3339-5.6-SECFRAC", f"2026-12-31T23:59:59.{frac}Z", f"Rounding cliff .{frac}")

    # 2. Separator character sweep (ASCII punctuation, letters, whitespace, CJK, emoji)
    for sep, label in [
        ("T", "T"),
        ("t", "t"),
        (" ", "space"),
        ("_", "underscore"),
        ("-", "hyphen"),
        ("/", "slash"),
        ("X", "X"),
        ("0", "digit 0"),
        ("\t", "tab"),
        ("\n", "newline"),
        ("\u00a0", "NBSP"),
        ("中", "CJK char"),
        ("🚀", "emoji"),
    ]:
        add("explore_separator", "RFC3339-5.6-SEP", f"2026-12-28{sep}12:00:00Z", f"Separator={label}")

    # 3. Offset hour sweep (+13:59, +14:00, +14:01, +15:00, +23:59, +24:00, -14:01, -23:59, -24:00, +00:00:01)
    for off in ["+13:59", "+14:00", "+14:01", "+15:00", "+23:59", "+24:00", "-14:00", "-14:01", "-23:59", "-24:00", "+00:00:01", "-00:00:01", "+00:60", "+0800", "+08"]:
        add("explore_offset", "RFC3339-4.2", f"2026-12-28T12:00:00{off}", f"Offset={off}")

    # 4. Calendar rollover sweep (month ends & century leap years)
    for d in ["2026-02-28", "2026-02-29", "2026-02-30", "2026-02-31", "2026-04-31", "2026-06-31", "2026-09-31", "2026-11-31", "1900-02-29", "2100-02-29", "2024-02-29", "2026-12-32"]:
        add("explore_calendar", "RFC3339-5.7-CALENDAR", f"{d}T00:00:00Z", f"Date={d}")

    # 5. Leap-second edge sweep (hour-24 probes held locally per Option-B conservative policy)
    for t in ["23:59:59Z", "23:59:60Z", "23:59:60.0Z", "23:59:60.999Z", "23:59:61Z"]:
        add("explore_time", "RFC3339-5.7-LEAPSEC", f"2016-12-31T{t}", f"Time={t}")

    # 6. RFC 9557 IXDTF annotation sweep (critical-conflict, experimental-key, and dot-segment probes held locally per Option-B)
    for suf, label in [
        ("Z[UTC]", "Z[UTC]"),
        ("Z[Etc/UTC]", "Z[Etc/UTC]"),
        ("Z[Asia/Shanghai]", "Z[Asia/Shanghai]"),
        ("+08:00[Asia/Shanghai]", "+08:00[Asia/Shanghai] consistent"),
        ("+09:00[Asia/Shanghai]", "+09:00[Asia/Shanghai] elective conflict"),
        ("-00:00[Asia/Shanghai]", "-00:00[Asia/Shanghai] unknown offset + zone"),
        ("+00:00[Asia/Shanghai]", "+00:00[Asia/Shanghai] explicit +00:00 conflict"),
        ("Z[u-ca=iso8601]", "standard u-ca=iso8601"),
        ("Z[u-ca=gregory][u-ca=chinese]", "duplicate u-ca elective"),
        ("Z[!u-ca=gregory][u-ca=chinese]", "duplicate u-ca first critical"),
        ("Z[unknown-key=val]", "unknown elective tag"),
        ("Z[!unknown-key=val]", "unknown critical tag"),
        ("Z[+08:00]", "Z + offset timezone [+08:00]"),
        ("+08:00[+08:00]", "consistent offset timezone"),
        ("+08:00[+09:00]", "conflicting offset timezone elective"),
    ]:
        add("explore_rfc9557", "RFC9557-3.3-CRITICAL", f"2026-07-08T00:14:07{suf}", f"IXDTF {label}")

    return candidates


def signature_of(row: dict[str, Any]) -> str:
    """Build a canonical fingerprint of which engines accepted/rejected and which distinct instants/dates emerged."""
    parts = []
    for eid, r in row["results"].items():
        if r["status"] == "ok":
            # Include relative ordering/bucket of instant + utc_ymd to preserve exact semantic disagreement pattern
            parts.append(f"{eid}:ok:{r.get('utc_ymd')}:{r.get('offset_kind')}")
        else:
            parts.append(f"{eid}:err")
    sev = row["classification"]["severity"]
    n_inst = row["classification"]["distinct_instant_count"]
    return f"{sev}|inst={n_inst}|" + ",".join(parts)


def minimize_fractional_boundary(seed_row: dict[str, Any], all_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Find the shortest input in the same signature cluster (delta-minimized representative)."""
    target_sig = signature_of(seed_row)
    same = [r for r in all_rows if signature_of(r) == target_sig]
    same.sort(key=lambda r: (len(r["input"]), r["input"]))
    shortest = same[0]
    return {
        "signature": target_sig,
        "severity": shortest["classification"]["severity"],
        "minimal_input": shortest["input"],
        "minimal_length": len(shortest["input"]),
        "cluster_size": len(same),
        "example_id": shortest["id"],
        "max_delta_human": shortest["classification"]["max_delta_human"],
        "distinct_utc_ymds": shortest["classification"]["distinct_utc_ymds"],
        "ok_count": shortest["classification"]["ok_count"],
        "err_count": shortest["classification"]["err_count"],
        "member_inputs": [r["input"] for r in same[:6]],
    }


def run_exploration() -> dict[str, Any]:
    """Run deterministic mutation explorer and group into delta-minimized unique divergence clusters."""
    candidates = generate_exploration_candidates()
    run_data = run_differential_suite(candidates)
    rows = run_data["rows"]

    seen_sigs: set[str] = set()
    clusters: list[dict[str, Any]] = []
    for row in rows:
        sig = signature_of(row)
        if sig in seen_sigs:
            continue
        seen_sigs.add(sig)
        if row["classification"]["severity"] != "S5_AGREE":
            clusters.append(minimize_fractional_boundary(row, rows))

    clusters.sort(
        key=lambda c: (
            {"S1_BOUNDARY_CROSSING": 1, "S2_SILENT_INSTANT_SHIFT": 2, "S3_SEMANTIC_METADATA_SPLIT": 3, "S4_ACCEPT_REJECT_SPLIT": 4}.get(
                c["severity"], 9
            ),
            c["minimal_length"],
        )
    )

    return {
        "schema_version": "1.0",
        "generated_at_utc": run_data["generated_at_utc"],
        "safety_gate": run_data["safety_gate"],
        "total_probes": len(candidates),
        "public_safe_probes": len(rows),
        "unique_divergence_clusters": len(clusters),
        "clusters": clusters,
    }

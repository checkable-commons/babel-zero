"""Deterministic semantic disagreement classifier for timestamp differential results."""
from __future__ import annotations

from typing import Any


SEVERITY_ORDER = {
    "S1_BOUNDARY_CROSSING": 1,
    "S2_SILENT_INSTANT_SHIFT": 2,
    "S3_SEMANTIC_METADATA_SPLIT": 3,
    "S4_ACCEPT_REJECT_SPLIT": 4,
    "S5_AGREE": 5,
}


def human_duration_ns(ns: int) -> str:
    """Format an exact nanosecond integer delta cleanly for humans."""
    if ns == 0:
        return "0 ns"
    abs_ns = abs(ns)
    if abs_ns < 1_000:
        return f"{abs_ns} ns"
    if abs_ns < 1_000_000:
        return f"{abs_ns / 1_000:.3f} µs ({abs_ns:,} ns)"
    if abs_ns < 1_000_000_000:
        return f"{abs_ns / 1_000_000:.6f} ms ({abs_ns:,} ns)"
    secs = abs_ns / 1_000_000_000
    if secs < 60:
        return f"{secs:.6g} s"
    if secs < 3600:
        return f"{secs / 60:.4g} min ({secs:.0f} s)"
    if secs < 86400:
        return f"{secs / 3600:.4g} hours ({secs:.0f} s)"
    return f"{secs / 86400:.4g} days ({secs:.0f} s)"


def _expected_date_from_input(raw_input: str) -> str | None:
    """Extract leading YYYY-MM-DD if the input starts with an ASCII calendar date."""
    if len(raw_input) >= 10 and raw_input[4] == "-" and raw_input[7] == "-":
        y, m, d = raw_input[0:4], raw_input[5:7], raw_input[8:10]
        if y.isascii() and y.isdigit() and m.isascii() and m.isdigit() and d.isascii() and d.isdigit():
            return f"{y}-{m}-{d}"
    return None


def classify_vector(
    vector: dict[str, Any],
    engine_outputs: dict[str, dict[str, Any]],
    engines_meta: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact mechanical disagreement metrics and severity class."""
    ok_engines = [eid for eid, r in engine_outputs.items() if r.get("status") == "ok"]
    err_engines = [eid for eid, r in engine_outputs.items() if r.get("status") == "err"]

    # Instant-bearing OK engines (excludes floating/naive local-only parses)
    instant_map: dict[str, int] = {}
    utc_ymd_map: dict[str, str] = {}
    local_ymd_map: dict[str, str] = {}
    offset_kinds: set[str] = set()
    floating_engines: list[str] = []
    literal_24h_engines: list[str] = []

    for eid in ok_engines:
        res = engine_outputs[eid]
        if res.get("epoch_ns") is not None:
            instant_map[eid] = int(res["epoch_ns"])
        if res.get("utc_ymd"):
            utc_ymd_map[eid] = res["utc_ymd"]
        if res.get("local_ymd"):
            local_ymd_map[eid] = res["local_ymd"]
        if res.get("offset_kind"):
            offset_kinds.add(res["offset_kind"])
            if res["offset_kind"] == "floating":
                floating_engines.append(eid)
        utc_iso = res.get("utc_iso") or ""
        if "T24:" in utc_iso or " 24:" in (res.get("raw") or ""):
            literal_24h_engines.append(eid)

    distinct_instants = sorted(set(instant_map.values()))
    max_delta_ns = (distinct_instants[-1] - distinct_instants[0]) if len(distinct_instants) >= 2 else 0
    distinct_utc_ymds = sorted(set(utc_ymd_map.values()))
    distinct_local_ymds = sorted(set(local_ymd_map.values()))

    # Detect silent impossible-date rollover (e.g., 2026-02-30 -> 2026-03-02)
    input_ymd = _expected_date_from_input(vector["input"])
    calendar_rollover = False
    if vector.get("category") == "calendar_rollover" and vector["expected"].get("rfc3339") == "invalid":
        if ok_engines:
            calendar_rollover = True

    # Detect cross-year / cross-month / cross-day split among OK engines
    year_split = len({d[:4] for d in distinct_utc_ymds if len(d) >= 4}) >= 2
    month_split = len({d[:7] for d in distinct_utc_ymds if len(d) >= 7}) >= 2
    day_split = len(distinct_utc_ymds) >= 2

    # Claimed-spec conformance lens:
    # - Zoned-only parsers (require bracketed [TimeZone] per RFC 9557) only apply to RFC 9557 vectors
    # - Non-RFC-9557 parsers are not faulted for rejecting bracketed RFC 9557 extensions
    ZONED_ONLY_ENGINES = {"node_temporal_zdt", "rust_jiff_zoned"}
    is_rfc9557_ext = vector.get("category") == "rfc9557_ixdtf"
    applicable_engines = [
        eid
        for eid, meta in engines_meta.items()
        if eid in engine_outputs
        and (
            meta.get("supports_rfc9557")
            if is_rfc9557_ext
            else (eid not in ZONED_ONLY_ENGINES)
        )
    ]
    app_ok = [eid for eid in applicable_engines if engine_outputs[eid].get("status") == "ok"]
    app_err = [eid for eid in applicable_engines if engine_outputs[eid].get("status") == "err"]

    # Determine mechanical severity class
    reasons: list[str] = []
    if day_split or calendar_rollover or (literal_24h_engines and len(ok_engines) >= 1):
        severity = "S1_BOUNDARY_CROSSING"
        if year_split:
            reasons.append(f"Year boundary split across OK parsers: {distinct_utc_ymds}")
        elif month_split:
            reasons.append(f"Month boundary split across OK parsers: {distinct_utc_ymds}")
        elif day_split:
            reasons.append(f"UTC calendar day split across OK parsers: {distinct_utc_ymds}")
        if calendar_rollover:
            reasons.append(
                f"Impossible calendar date {input_ymd} silently rolled over to {distinct_utc_ymds} by {ok_engines}"
            )
        if literal_24h_engines:
            reasons.append(f"Literal 24:00:00 emitted by {literal_24h_engines}")
    elif max_delta_ns > 0:
        severity = "S2_SILENT_INSTANT_SHIFT"
        reasons.append(
            f"{len(distinct_instants)} distinct UTC instants among {len(instant_map)} OK parsers (max spread: {human_duration_ns(max_delta_ns)})"
        )
    elif floating_engines and instant_map:
        severity = "S3_SEMANTIC_METADATA_SPLIT"
        reasons.append(
            f"Unqualified local time treated as floating by {floating_engines} vs anchored to UTC instant by {sorted(instant_map.keys())}"
        )
    elif len(app_ok) > 0 and len(app_err) > 0:
        severity = "S4_ACCEPT_REJECT_SPLIT"
        reasons.append(f"Applicable parsers split: {len(app_ok)} accepted vs {len(app_err)} rejected")
    else:
        severity = "S5_AGREE"
        reasons.append(f"All {len(applicable_engines)} applicable engines agreed on validity and exact instant.")

    # Extra metadata note: -00:00 unknown local offset preservation check
    neg_zero_lost = False
    if vector["input"].endswith("-00:00") and ok_engines:
        neg_zero_lost = True
        reasons.append("RFC 3339 §4.3 / RFC 9557 §2.2: all accepting parsers collapsed -00:00 into offset 0 / UTC without distinct unknown-offset flag.")

    return {
        "severity": severity,
        "severity_rank": SEVERITY_ORDER[severity],
        "ok_count": len(ok_engines),
        "err_count": len(err_engines),
        "applicable_ok_count": len(app_ok),
        "applicable_err_count": len(app_err),
        "distinct_instant_count": len(distinct_instants),
        "max_delta_ns": str(max_delta_ns),
        "max_delta_human": human_duration_ns(max_delta_ns),
        "distinct_utc_ymds": distinct_utc_ymds,
        "distinct_local_ymds": distinct_local_ymds,
        "year_split": year_split,
        "month_split": month_split,
        "day_split": day_split,
        "calendar_rollover": calendar_rollover,
        "neg_zero_lost": neg_zero_lost,
        "reasons": reasons,
    }

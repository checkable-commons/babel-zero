#!/usr/bin/env python3
"""Babel-Zero CLI — Executable Charter & Differential Observatory.

Commands:
  python -B babel.py run       Execute all real local parsers on corpus/vectors.json -> data/results.json
  python -B babel.py explore   Run deterministic mutation explorer + delta minimizer -> data/exploration.json
  python -B babel.py build     Build bilingual static HTML explorer -> index.html + data/manifest.json
  python -B babel.py verify    Offline integrity, schema, Option-B safety gate, and SHA-256 verification
  python -B babel.py inspect <ID>  Inspect one vector across all engines in terminal
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from babel_zero.explorer import run_exploration
from babel_zero.runner import run_differential_suite, sha256_file
from babel_zero.triage import CRASH_KEYWORDS


def cmd_run() -> int:
    corpus_path = ROOT / "corpus" / "vectors.json"
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    print(f"[babel-zero] Running {len(corpus['vectors'])} clause-anchored vectors across local production parsers...")
    results = run_differential_suite(corpus["vectors"])
    out_path = ROOT / "data" / "results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # Also export machine-readable JSONL for CI consumption
    jsonl_path = ROOT / "data" / "vectors.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as f:
        for row in results["rows"]:
            f.write(
                json.dumps(
                    {
                        "id": row["id"],
                        "category": row["category"],
                        "clause_id": row["clause_id"],
                        "input": row["input"],
                        "expected": row["expected"],
                        "severity": row["classification"]["severity"],
                        "max_delta_ns": row["classification"]["max_delta_ns"],
                        "distinct_utc_ymds": row["classification"]["distinct_utc_ymds"],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    s = results["summary"]
    sg = results["safety_gate"]
    print(f"[babel-zero] Engines executed: {s['engine_count']}")
    print(f"[babel-zero] Public-safe vectors: {sg['public_safe_count']} / {sg['total_evaluated']} (quarantined: {sg['quarantined_count']})")
    print(f"[babel-zero] Severity breakdown: {json.dumps(s['severity_counts'], sort_keys=True)}")
    print(f"[babel-zero] Wrote {out_path.relative_to(ROOT)} and {jsonl_path.relative_to(ROOT)}")
    return 0


def cmd_explore() -> int:
    print("[babel-zero] Running deterministic mutation explorer & delta minimizer...")
    report = run_exploration()
    out_path = ROOT / "data" / "exploration.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        f"[babel-zero] Probes: {report['total_probes']} | Public-safe: {report['public_safe_probes']} | "
        f"Quarantined: {report['safety_gate']['quarantined_count']} | "
        f"Unique divergence clusters: {report['unique_divergence_clusters']}"
    )
    return 0


def cmd_build() -> int:
    from babel_zero.site_builder import build_site

    build_site(ROOT)
    return 0


def cmd_verify() -> int:
    errors: list[str] = []
    results_path = ROOT / "data" / "results.json"
    clauses_path = ROOT / "spec" / "clauses.json"
    corpus_path = ROOT / "corpus" / "vectors.json"
    manifest_path = ROOT / "data" / "manifest.json"

    for p in [clauses_path, corpus_path, results_path]:
        if not p.exists():
            errors.append(f"Missing required file: {p.relative_to(ROOT)}")
    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return 1

    clauses_data = json.loads(clauses_path.read_text(encoding="utf-8"))
    clause_ids = {c["clause_id"] for c in clauses_data["clauses"]}
    results = json.loads(results_path.read_text(encoding="utf-8"))

    # 1. Verify Option-B Safety Gate invariant (zero crash/panic/quarantine leakage)
    if results.get("safety_gate", {}).get("quarantined_vectors_leaked") != 0:
        errors.append("Safety gate invariant failed: quarantined_vectors_leaked != 0")

    for row in results["rows"]:
        if row["clause_id"] not in clause_ids:
            errors.append(f"{row['id']}: unknown clause_id '{row['clause_id']}'")
        for eid, out in row["results"].items():
            if out.get("status") not in ("ok", "err"):
                errors.append(f"{row['id']}/{eid}: non-safe status '{out.get('status')}' in public data!")
            err_l = (out.get("error") or "").lower()
            for kw in CRASH_KEYWORDS:
                if kw in err_l:
                    errors.append(f"{row['id']}/{eid}: safety keyword '{kw}' leaked in public data!")

    # 2. Verify manifest SHA-256 checksums if present
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for rel, expected_hash in manifest.get("files", {}).items():
            fp = ROOT / rel
            if not fp.exists():
                errors.append(f"Manifest file missing: {rel}")
            else:
                actual = sha256_file(fp)
                if actual != expected_hash:
                    errors.append(f"SHA-256 mismatch for {rel}: expected {expected_hash[:12]}, got {actual[:12]}")

    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return 1

    print(
        f"[OK] Verified {len(results['rows'])} vectors across {results['summary']['engine_count']} engines, "
        f"{len(clause_ids)} RFC/ISO/ECMA clauses, Option-B safety gate clean, manifest hashes verified."
    )
    return 0


def cmd_inspect(vid: str) -> int:
    results = json.loads((ROOT / "data" / "results.json").read_text(encoding="utf-8"))
    matches = [r for r in results["rows"] if r["id"].lower() == vid.lower()]
    if not matches:
        print(f"Vector '{vid}' not found.")
        return 1
    row = matches[0]
    print(f"{row['id']} [{row['classification']['severity']}]  input={row['input']!r}")
    print(f"  Clause: {row['clause_id']} | Max spread: {row['classification']['max_delta_human']}")
    for reason in row["classification"]["reasons"]:
        print(f"  Note:   {reason}")
    print("-" * 88)
    for eid, out in row["results"].items():
        if out["status"] == "ok":
            print(f"  {eid:22s}  OK   utc={str(out['utc_iso']):31s}  raw={out['raw']}")
        else:
            print(f"  {eid:22s}  ERR  {out['error'][:70]}")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "run":
        return cmd_run()
    if cmd == "explore":
        return cmd_explore()
    if cmd == "build":
        return cmd_build()
    if cmd == "verify":
        return cmd_verify()
    if cmd == "inspect" and len(sys.argv) >= 3:
        return cmd_inspect(sys.argv[2])
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

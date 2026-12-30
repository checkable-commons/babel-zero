"""Unit & integration tests for Babel-Zero (offline, deterministic, Option-B safety gate)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from babel_zero.classify import classify_vector, human_duration_ns
from babel_zero.triage import inspect_vector_safety, write_quarantine_record


class TestSafetyGateOptionB(unittest.TestCase):
    def test_clean_ok_and_err_pass_gate(self):
        outs = {
            "e1": {"status": "ok", "raw": "2026-12-28T12:00:00Z", "error": None},
            "e2": {"status": "err", "raw": None, "error": "ValueError: invalid date"},
        }
        safe, reasons = inspect_vector_safety("V1", "2026-12-28T12:00:00Z", outs, {"e1": 1.0, "e2": 1.2})
        self.assertTrue(safe)
        self.assertEqual(reasons, [])

    def test_crash_status_fails_closed(self):
        outs = {
            "e1": {"status": "crash", "raw": None, "error": "NonZeroExit(139)"},
        }
        safe, reasons = inspect_vector_safety("V2", "bad", outs)
        self.assertFalse(safe)
        self.assertTrue(any("non-standard status" in r for r in reasons))

    def test_panic_keyword_fails_closed(self):
        outs = {
            "e1": {"status": "err", "raw": None, "error": "thread 'main' panicked at index out of bounds"},
        }
        safe, reasons = inspect_vector_safety("V3", "bad", outs)
        self.assertFalse(safe)
        self.assertTrue(any("panicked at" in r for r in reasons))

    def test_latency_anomaly_fails_closed(self):
        outs = {"e1": {"status": "ok", "raw": "ok", "error": None}}
        safe, reasons = inspect_vector_safety("V4", "slow", outs, {"e1": 5000.0})
        self.assertFalse(safe)
        self.assertTrue(any("latency anomaly" in r for r in reasons))

    def test_quarantine_writer_creates_local_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            qdir = Path(tmp) / "quarantine"
            p = write_quarantine_record(qdir, "Q1", "raw-input", ["crash"], {"e1": {"status": "crash"}})
            self.assertTrue(p.exists())
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(data["vector_id"], "Q1")
            self.assertEqual(data["policy"], "Option-B Strict Conservative Gate")


class TestClassifier(unittest.TestCase):
    def setUp(self):
        self.meta = {
            "eng_a": {"supports_rfc9557": False},
            "eng_b": {"supports_rfc9557": False},
            "node_temporal_zdt": {"supports_rfc9557": True},
        }

    def test_year_boundary_split_is_s1(self):
        vec = {"id": "T1", "category": "precision_boundary", "input": "2026-12-31T23:59:59.999999999Z", "expected": {"rfc3339": "valid"}}
        outs = {
            "eng_a": {"status": "ok", "epoch_ns": "1798761599999999999", "utc_ymd": "2026-12-31", "local_ymd": "2026-12-31", "offset_kind": "utc_z_normalized", "utc_iso": "2026-12-31T23:59:59.999999999Z", "raw": "a"},
            "eng_b": {"status": "ok", "epoch_ns": "1798761600000000000", "utc_ymd": "2027-01-01", "local_ymd": "2027-01-01", "offset_kind": "utc_z_normalized", "utc_iso": "2027-01-01T00:00:00.000000000Z", "raw": "b"},
        }
        c = classify_vector(vec, outs, self.meta)
        self.assertEqual(c["severity"], "S1_BOUNDARY_CROSSING")
        self.assertTrue(c["year_split"])
        self.assertEqual(c["max_delta_ns"], "1")

    def test_zoned_only_parser_does_not_taint_baseline_consensus(self):
        vec = {"id": "T2", "category": "baseline", "input": "2026-12-28T12:00:00Z", "expected": {"rfc3339": "valid"}}
        outs = {
            "eng_a": {"status": "ok", "epoch_ns": "1798459200000000000", "utc_ymd": "2026-12-28", "local_ymd": "2026-12-28", "offset_kind": "utc_z_normalized", "utc_iso": "2026-12-28T12:00:00.000000000Z", "raw": "a"},
            "eng_b": {"status": "ok", "epoch_ns": "1798459200000000000", "utc_ymd": "2026-12-28", "local_ymd": "2026-12-28", "offset_kind": "utc_z_normalized", "utc_iso": "2026-12-28T12:00:00.000000000Z", "raw": "b"},
            "node_temporal_zdt": {"status": "err", "epoch_ns": None, "error": "missing bracket timezone"},
        }
        c = classify_vector(vec, outs, self.meta)
        self.assertEqual(c["severity"], "S5_AGREE")

    def test_human_duration_formatting(self):
        self.assertEqual(human_duration_ns(0), "0 ns")
        self.assertEqual(human_duration_ns(50), "50 ns")
        self.assertIn("ms", human_duration_ns(1_000_000))
        self.assertIn("hours", human_duration_ns(28800 * 1_000_000_000))


class TestPublishedDatasetIntegrity(unittest.TestCase):
    def test_results_and_clauses_are_valid_and_safe(self):
        results_path = ROOT / "data" / "results.json"
        clauses_path = ROOT / "spec" / "clauses.json"
        self.assertTrue(results_path.exists(), "Run `python -B babel.py run` first")
        results = json.loads(results_path.read_text(encoding="utf-8"))
        clauses = json.loads(clauses_path.read_text(encoding="utf-8"))
        clause_ids = {c["clause_id"] for c in clauses["clauses"]}

        self.assertEqual(results["safety_gate"]["quarantined_vectors_leaked"], 0)
        self.assertGreaterEqual(results["summary"]["engine_count"], 10)
        self.assertGreaterEqual(len(results["rows"]), 60)

        # Control vector TS-001 must have full agreement across all non-zoned engines
        ts001 = next(r for r in results["rows"] if r["id"] == "TS-001")
        self.assertEqual(ts001["classification"]["severity"], "S5_AGREE")
        self.assertEqual(ts001["classification"]["distinct_instant_count"], 1)

        # Verify every published row links to a real clause and has zero crash status
        for row in results["rows"]:
            self.assertIn(row["clause_id"], clause_ids)
            for eid, out in row["results"].items():
                self.assertIn(out["status"], ("ok", "err"), f"Unsafe status leaked in {row['id']}/{eid}")

    def test_no_pii_local_paths_or_inline_handlers_in_public_artifacts(self):
        import re
        for rel in ("data/results.json", "data/exploration.json", "data/cases.json", "index.html"):
            fp = ROOT / rel
            if not fp.exists():
                continue
            text = fp.read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r"[A-Za-z]:\\Users\\|H:\\Project Dream", text),
                f"Local Windows path leaked in {rel}",
            )
            self.assertIsNone(
                re.search(r"[\w.+-]+@(?:gmail|qq|163|outlook)\.com", text),
                f"Personal email leaked in {rel}",
            )
            self.assertNotIn("中国标准时间", text, f"Host OS locale leaked in {rel}")
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("onclick=", html, "Inline onclick handler found in index.html")
        self.assertNotIn("oninput=", html, "Inline oninput handler found in index.html")
        self.assertNotIn("onchange=", html, "Inline onchange handler found in index.html")
        self.assertIn("script-src 'self'", html, "Strict external-only script-src CSP missing")
        self.assertNotIn("script-src 'unsafe-inline'", html, "Unsafe inline script CSP must not be present")

    def test_quarantined_cases_absent_from_public_repo(self):
        """Ensure items held under Option-B conservative quarantine do not appear in any public artifact."""
        forbidden_tokens = [
            "TS-019", "TS-020", "TS-021", "TS-055", "TS-057", "TS-062", "TS-064",
            "T24:00:00Z", "T24:00:01Z", "Z[..]", "Z[.]", "Europe/..", "_foo=bar", "_exp=1",
            "[!+02:00]", "[!+09:00]", "+00:00[!Europe/London]", "+09:00[!Asia/Shanghai]",
        ]
        public_paths = [
            "corpus/vectors.json",
            "src/babel_zero/explorer.py",
            "data/cases.json",
            "data/results.json",
            "data/vectors.jsonl",
            "data/exploration.json",
            "index.html",
            "app.js",
            "README.md",
        ]
        for rel in public_paths:
            text = (ROOT / rel).read_text(encoding="utf-8")
            for tok in forbidden_tokens:
                self.assertNotIn(tok, text, f"Quarantined token {tok!r} leaked into {rel}")


if __name__ == "__main__":
    unittest.main()

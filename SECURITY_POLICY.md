# Security & Responsible Disclosure Policy (Option B — Strict Conservative Mode)

Babel-Zero is a **public-good specification conformance and interoperability observatory**, not a vulnerability exploitation toolkit.

## Hard Publishing Boundary

This project enforces a strict **Option B Conservative Disclosure Gate** in code (`src/babel_zero/triage.py`) before any result can enter `data/` or the public web build:

1. **Allowed in Public Corpus (`public_safe`)**:
   - Specification conformance disagreements (RFC 3339, RFC 9557, ISO 8601-1, ECMA-262) across real production implementations.
   - Non-weaponizable silent semantic divergences (e.g., subsecond rounding vs. truncation, calendar rollover, separator leniency, offset range limits, leap-second handling, IXDTF annotation mismatches).
2. **Strictly Quarantined Locally (`quarantine/`, gitignored — NEVER Committed or Published)**:
   - Any input that triggers a process crash, unhandled runtime panic, segmentation fault, memory corruption, or abnormal non-zero exit from a target parser.
   - Any input that triggers abnormal latency / resource exhaustion (ReDoS, CPU hang, memory spike beyond timeout thresholds).
   - Any finding assessed as a weaponizable security vulnerability (authentication/signature bypass, remote code execution, sandbox escape, or active 0-day exploit primitive).

## Enforcement Mechanics

- `quarantine/` and `.work/` are listed in `.gitignore`.
- `babel.py verify` and `tests/test_safety_gate.py` fail closed if any quarantined record, crash output, or high-risk anomaly attempts to pass into `data/results.json`, `data/cases.json`, or `index.html`.
- If a high-severity security defect is ever encountered during local testing, it remains sealed on local disk only and is never released publicly.

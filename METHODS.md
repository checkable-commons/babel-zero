# Methodology & Reproducibility

## Core Principle: Zero AI Adjudication

AI is used ONLY to decompose natural-language specifications into testable hypotheses, design mutation operators, and write clear human-readable explanations. **AI never decides the verdict of any test case.** Every row in `data/results.json` is produced directly by executing real, unmodified production libraries installed locally.

## Canonical Normalization Schema

Each target adapter receives identical JSONL requests (`{"id": "...", "input": "..."}`) over `stdin` and emits normalized JSONL verdicts over `stdout`:

- `status`: `"ok"` or `"err"` (any non-zero process exit, timeout, or runtime panic is caught by the runner as `"crash"` and routed immediately to local `quarantine/`).
- `epoch_ns`: Exact integer string of nanoseconds since `1970-01-01T00:00:00Z` (big-integer string to prevent IEEE-754 float precision loss). `null` if the parser returned an error or a floating/naive local timestamp without a UTC instant.
- `utc_iso`: Canonical UTC timestamp string (`YYYY-MM-DDTHH:MM:SS.nnnnnnnnnZ`) derived from the parsed value.
- `utc_ymd` / `local_ymd`: UTC calendar date and parsed local calendar date (`YYYY-MM-DD`).
- `offset_seconds`: Numeric UTC offset in seconds (if preserved by the API).
- `offset_kind`: Whether the parser preserved explicit offset vs. normalized `Z` / `-00:00` vs. parsed as floating local time.
- `tz_annotation`: Resolved IANA or offset time zone annotation (for RFC 9557 / IXDTF parsers).
- `raw`: Native library string serialization.

## Semantic Disagreement Taxonomy

For every input string across all executed engines, Babel-Zero computes a deterministic disagreement class:

| Code | Severity Label | Exact Mechanical Definition |
| :--- | :--- | :--- |
| `S1_BOUNDARY_CROSSING` | Calendar Boundary Split | At least two engines return `ok` AND disagree on `utc_ymd` (different day, month, or year!) — or an engine silently rolls an impossible calendar date (e.g., Feb 30) into a real calendar date. |
| `S2_SILENT_INSTANT_SHIFT` | Silent Instant Shift | At least two engines return `ok` with non-null `epoch_ns` that differ (`max(epoch_ns) != min(epoch_ns)`), while both stay on the same UTC date (e.g., precision truncation vs. rounding, leap-second clamping vs. rollover, or offset/zone conflict resolution). |
| `S3_SEMANTIC_METADATA_SPLIT` | Semantic / Offset Metadata Split | Engines agree on instant (or floating parse) where applicable, OR disagree on floating vs. UTC-anchored interpretation (e.g., SQLite assuming UTC for unqualified local time while Python treats it as naive/floating) or RFC 3339/9557 `-00:00` / `Z` / timezone annotation semantics. |
| `S4_ACCEPT_REJECT_SPLIT` | Accept / Reject Fracture | Engines disagree on whether the input is valid (`some ok`, `some err`), while all accepting engines agree on the exact instant and date. Evaluated separately for **spec-claiming engines** vs. **all ecosystems**. |
| `S5_AGREE` | Full Consensus | Every applicable engine agrees on validity and exact nanosecond instant. |

## Two Evaluation Lenses (Preventing False Blame)

1. **Claimed-Spec Lens**: An engine is only checked for conformance against standards it explicitly claims to support (e.g., `rust_chrono::parse_from_rfc3339` is NOT faulted for rejecting an RFC 9557 `[Europe/London]` bracket suffix).
2. **Cross-Ecosystem Interop Lens**: Shows the real-world blast radius when Service A emits a string valid under one standard and Service B parses it with a different ecosystem's standard library.

## Deterministic Mutation Explorer & Delta Minimizer

Beyond the curated clause-anchored corpus (`corpus/clauses.json`), `babel.py explore` runs a seeded deterministic mutator (`src/babel_zero/explorer.py`) to probe boundary conditions (fractional digit sweeps, arbitrary separator sweeps, offset sweeps from `-24:00` to `+24:00`, invalid calendar dates, leap-second shifts, IXDTF critical flags, experimental `_` keys, and Unicode/whitespace perturbations). Whenever a novel divergence signature is found, `src/babel_zero/minimizer.py` shrinks the input to a minimal counterexample preserving the exact disagreement signature.

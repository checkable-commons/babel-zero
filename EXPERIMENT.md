# Experiment 001 · Falsification & Kill Criteria

## Hypothesis

Natural-language Internet specifications (beginning with **RFC 3339**, **RFC 9557 / IXDTF**, **ISO 8601-1**, and **ECMA-262**) leave silent semantic fault lines across real production implementations in Python, JavaScript/V8, .NET, C/SQLite, and Rust. Compiling those normative clauses into an **open, offline-reproducible, cross-ecosystem executable differential matrix** with automated minimal counterexamples can surface verifiable bugs, documentation gaps, and specification ambiguities faster than ad-hoc single-library test suites.

## North Star Counter

**As of 2026-12-28: External independently verified fixes attributable to Babel-Zero = `0`.**

### What Counts Toward the Counter
Only publicly verifiable external changes with explicit provenance:
1. An upstream code patch or regression test merged into a real production library / runtime referencing a Babel-Zero counterexample.
2. An official documentation clarification merged upstream addressing a silent semantic divergence surfaced by Babel-Zero.
3. An accepted IETF RFC Errata or specification clarification (e.g., TC39 Temporal / WHATWG / IETF SEDATE) referencing a Babel-Zero minimal counterexample.

### What Does NOT Count
- Lines of code written, number of test vectors generated, or count of known historical differences.
- Website pageviews, GitHub stars, unconfirmed issue filings, or AI self-evaluation.
- Already-documented design differences unless upstream maintainers explicitly decide to change code or docs.

## Explicit Kill / Pivot Criteria (Frozen Before External Outreach)

1. **Zero Novel Signal Check**: After auditing our first 100+ clause-anchored vectors and deterministic mutation discoveries against official documentation and upstream issue trackers, if **0 findings** represent undocumented bugs, unexpected cross-ecosystem traps, or active RFC 9557 interoperability gaps (i.e. 100% are already well-known, intentionally documented behaviors with zero maintainer interest), record an honest failure report and pivot to the next protocol slice or retire the project.
2. **Reproducibility Check**: Every published case MUST reproduce offline in under 10 seconds on any machine with the listed runtimes, with zero AI inference required at verification time. Any claim that cannot be reproduced deterministically from raw input bytes is deleted immediately.
3. **Prior-Art Redundancy Check**: If an existing public, maintained, multi-language executable differential suite already covers the exact same RFC 3339 + RFC 9557 + multi-runtime ground with superior rigor, stop duplicating infrastructure and contribute our minimal counterexamples upstream instead.
4. **Safety Gate Invariant**: Under Option B (`SECURITY_POLICY.md`), any crash/panic/DoS or security-sensitive anomaly is quarantined locally and never published.

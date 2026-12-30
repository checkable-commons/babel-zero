# Security Policy

Babel-Zero is an offline-reproducible **specification conformance and interoperability observatory** operating under a strict conservative disclosure boundary (see [SECURITY_POLICY.md](SECURITY_POLICY.md)).

## Scope

- Published findings document **non-weaponizable specification and correctness discrepancies** across real timestamp parsers (RFC 3339, RFC 9557, ISO 8601-1, ECMA-262).
- No exploit code, memory-corruption inputs, or remote-attack primitives are published in this repository.
- Any crash, panic, resource-exhaustion anomaly, or suspected security defect discovered during local testing is sealed locally in gitignored `quarantine/` and never committed.

## Reporting a Security Concern

If you believe any test vector, script, or generated page in this repository poses a security risk—or if an upstream maintainer determines that a listed conformance discrepancy has security impact—please report it privately using **GitHub Private Vulnerability Reporting** (`Security` → `Advisories` → `Report a vulnerability` on this repository).

Please do **not** open a public issue for sensitive security reports, and do **not** attach private credentials or unverified external executables.

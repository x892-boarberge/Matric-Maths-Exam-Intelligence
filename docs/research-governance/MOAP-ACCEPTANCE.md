# Production acceptance gates
All gates are mandatory; this document does not certify passage.
- Matched synthetic benchmark: identical target rows, frozen history, known item and skill, reported exclusions, multiple seeds and uncertainty. No model promotion on a single score.
- Dependency environments: resolved hash-locked dependencies, pip check, vulnerability and license review, reproducible installation on supported platforms.
- Dashboard: isolated synthetic data, read-only analytics credentials, authenticated access, all five aggregation levels reconciled against source, no individual data or public exposure.
- Protected regression: all existing failures resolved, no new failures, mathematical marking and diagnosis unchanged.
- Scientific validation: convergence, calibration, missingness, sensitivity, provenance and independent review. Synthetic evidence does not authorize population claims.
- Production merge requires explicit acceptance after evidence review.

## Phase C interim register — 2026-12-19

| Gate | Status | Evidence |
|---|---|---|
| Matched synthetic benchmark | Pass (pipeline only) | results/moap_phase_b.json; results/moap_phase_b_paired.md |
| Artifact integrity | Closed | results/moap_phase_b_blob_integrity.md; Git blob identity supersedes requested field diff |
| Dependency environments | Not assessed in full | Phase B pinned install; hash locks, license/security review outstanding |
| Dashboard | Not assessed | No deployment authorized |
| Protected regression overall | Fail | Existing debt; original criterion unchanged |
| Pre-existing unresolved failures | Fail | Run 50270159873: baseline and research each 10 failures, 26 xfailed; predates Phase B |
| New failures introduced by Phase B | Not assessed | Compare exact failure IDs and dependency versions from jobs 155762350503 and 155762350722, run 50480841313; isolate Phase B range if differences appear |
| Marking unchanged | Not assessed | Audit changed paths and transitive marking dependencies against pinned baseline 533ca18eb1842b0fa2090a1eff4499706891fd4d; inspect protected fixture test outcomes; unchanged source alone does not establish unchanged behavior if dependencies differ |
| Diagnosis unchanged | Not assessed | Same commit-range audit and protected diagnosis fixture outcomes |
| Scientific validation | Not assessed in full | Synthetic results only |
| Production merge | Fail (not authorized) | Explicit acceptance required |

Named test evidence pending run 50480841400. Governance decision required: fix carried-in failures, explicitly amend gate, or explicitly authorize documented exception. No amendment or exception is granted by this register. Recommend fixing failures; no production merge.

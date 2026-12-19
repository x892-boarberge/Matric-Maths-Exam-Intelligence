# GDR-001 Stage A evidence provenance
Verification date: 2026-12-19. Digests reported matched on prior local verification.
| Artifact | Run | ID | SHA-256 |
|---|---|---|---|
| Diagnostic | 50521935187 | [17322494867](https://github.com/x892-boarberge/Matric-Maths-Exam-Intelligence/actions/runs/50521935187/artifacts/17322494867) | 601e63d8bdd77578cbfc4776c5e42a3490f14b7373fcc212c46086e5b60f9651 |
| Baseline | 50514243589 | [17321263449](https://github.com/x892-boarberge/Matric-Maths-Exam-Intelligence/actions/runs/50514243589/artifacts/17321263449) | 5a141859eca23e1e0c40d4416e547fd3022c5a1ec3231ddbbbbdade220f2cf5a |
| Research | 50514243589 | [17322371861](https://github.com/x892-boarberge/Matric-Maths-Exam-Intelligence/actions/runs/50514243589/artifacts/17322371861) | c97dd00fa9d6f032ff5155be122a559e43bd0f1b939b4339ca19627b9237aa37 |
Provenance manifest complete; raw ZIPs remain Actions artifacts subject to retention. Fresh extracted text archive not independently confirmed committed.
Baseline 533ca18eb1842b0fa2090a1eff4499706891fd4d: 1059 pass, 10 fail, 26 xfail. Research 00f02d64f3b25729f3c90f75ba2b0d7395f0092f: 1091 pass, 10 fail, 26 xfail. Outcome identities match; symptom comparison pending.
Diagnostic branch diagnostics/gdr-001-stage-a, commit ece33656343666db79e93dbe5035e640ffc16e75, frozen, no merge authorized or performed by investigator. Deletion pending.
## Schema finding
learner_store.py:189–228,526–546: open_store calls legacy constructor without central migrations; production opening verifies schema separately. schema_migrations.py:1211–1217 registers source.001.learner_events.v2, callback at 921–922. Diagnostic observation: no such table: learner_events. Proposed Stage B boundary: invoke central migration runner in open_store, not constructor; preserve production readiness and in-memory fixture compatibility. Regression: open_store(tmp_path / "learner.sqlite") yields learner_events table; original integration tests unchanged. Failure 04 closure also requires OBS-002 event ordering correction and retry trace verification. OBS-003 false manual-request event remains separate critical integrity finding. UnicodeEncodeError CP1252 in diagnostic run: potential product fragility, attribution pending.
Stage A open; Stage B unauthorized; no remediation or merge.

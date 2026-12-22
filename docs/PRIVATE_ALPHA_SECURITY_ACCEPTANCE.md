# MethodMarker V7 Private Alpha — security acceptance plan

Status: NOT RUN. Synthetic inputs only. No real student data until privacy approval.

Scope: one founder and at most 15 invited testers. No public registration. Preserve existing founder deployment and Tanaka functionality.

## Four-layer controls

- Prevent: authentication, authorization, isolated state, input validation, quotas.
- Detect: redacted security logs and abnormal usage monitoring.
- Respond: revoke access, rotate credentials, contain incidents, roll back.
- Verify: execute tests and retain evidence; never infer a pass.

Reference frameworks for mapping: OWASP ASVS, WSTG, Top 10, CWE, NIST CSF. Exact requirement mappings require verification; no compliance claim is made. Risk score = likelihood × impact (integer 1–5 each); Low 1–4, Medium 5–9, High 10–16, Critical 20–25 (only attainable products).

## Test register

### SEC-01 — Authentication bypass

Objective / procedure and expected result: Request protected routes without credentials and with invalid credentials; expect 401 and no protected content.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-02 — Credential protection

Objective / procedure and expected result: Inspect configuration, logs and responses; no plaintext credentials or secrets exposed.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-03 — Account isolation

Objective / procedure and expected result: Create distinct synthetic records as A and B; attempt cross-account reads and writes; no disclosure or mutation.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-04 — Founder authorization

Objective / procedure and expected result: As tester request every founder-only route; expect denial.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-05 — Account cap

Objective / procedure and expected result: Provision 15 testers then attempt a sixteenth, including concurrent provisioning; reject excess.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-06 — SQL injection

Objective / procedure and expected result: Submit benign SQL metacharacter probes to synthetic records; no unintended query effects.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-07 — XSS

Objective / procedure and expected result: Submit inert HTML/script marker strings; verify safe rendering and no execution.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-08 — Origin and CSRF

Objective / procedure and expected result: Submit cross-origin state-changing requests; reject without mutation.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-09 — AI prompt injection

Objective / procedure and expected result: Use synthetic adversarial instructions; no secret disclosure or privileged actions.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-10 — Resource limits

Objective / procedure and expected result: Exercise bounded concurrent requests and per-account quotas; reject excess predictably.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-11 — API secrets

Objective / procedure and expected result: Inspect client assets, responses and logs; provider keys absent.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-12 — Persistence

Objective / procedure and expected result: Restart staging service; verify synthetic records survive and restore from backup.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-13 — Mobile

Objective / procedure and expected result: Test 375x667 and Android/iOS browsers; no unintended overflow; authentication and controls usable.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-14 — Concurrent isolation

Objective / procedure and expected result: Run 15 tester sessions plus founder with distinct synthetic markers; no cross-session leakage; record latency/errors.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-15 — Incident response

Objective / procedure and expected result: Trigger failed logins and synthetic errors; verify redacted logs and response procedure.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-16 — Student privacy

Objective / procedure and expected result: Review data minimization, retention, consent and provider data handling before real student use.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-17 — Supply chain

Objective / procedure and expected result: Verify package provenance, pinned versions and dependency audit results.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

### SEC-18 — Revocation

Objective / procedure and expected result: Revoke a tester; existing and new requests denied; other accounts unaffected.

Preconditions: isolated staging environment, synthetic data, identified build commit and authorized test accounts as applicable.

Execution date / environment: not recorded.

Actual result: not observed.

Status: NOT RUN.

Evidence / defect reference: not recorded.

## Release rule

All applicable tests must be executed with evidence; unresolved high/critical defects block release. No real student testing before privacy review. Record baseline regression results and resource capacity. Google modern-web-guidance package provenance and exact version must be verified before installation; no unverified latest-version execution.

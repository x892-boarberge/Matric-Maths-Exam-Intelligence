# 2025 P2 Q5.2.2 runtime-scoring addendum

**Date:** 2026-12-06 (Africa/Johannesburg)  
**Scope:** Official anchor answer forms only. The ten shifted candidate variants remain draft-only and are not activated.

## Source contract

The authentic November 2025 DBE Mathematics P2 memo, printed page 14 (SHA-256 `3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C`), accepts both `x in (180;360)` and `180 < x < 360`. Each complete answer is worth 2 marks. No intermediate partial-mark split is shown.

## Runtime result

Added an end-to-end `step_grader.grade_steps` regression in `tests/test_s7_2025_p2_q5.py`:

- Both official answer forms score **2/2**.
- Closed-endpoint near misses `x in [180;360]` and `180 <= x <= 360` score **0/2**.
- Focused Q5 suite: **10 passed in 14.63s**.

This confirms the loaded official CSV route scores the original anchor forms. It does not validate the candidate shifted variants' marking blueprints. Those pools retain an empty method-group list and `blocked_not_a_scoring_contract`; keep them unavailable to runtime assessment and mastery until a separately reviewed formative scoring contract exists.

## Scope and safety

No grader implementation, official CSV marking row, answer-release policy, mastery policy, pool status, or historical QA report was changed. The addendum supplements the prior independent review, which did not run the runtime scorer.

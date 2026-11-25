---
name: regression-testing
description: Design and execute focused regression tests for MethodMarker.
---

# Regression Testing

For every proposed change:

1. Identify the behaviour being protected.
2. Identify existing tests and callers.
3. Define expected behaviour before implementation.
4. Test normal cases.
5. Test boundary cases.
6. Test invalid inputs and failure paths.
7. Test interactions with existing functionality.

For mathematics:
- Test exact answers.
- Test equivalent valid forms where supported.
- Test incorrect answers.
- Test partial working where applicable.
- Test ambiguity and unsupported notation.
- Never assume a mathematically equivalent expression is handled correctly without testing it.

For evidence:
- Test missing observations separately from failures.
- Test timestamps and event ordering.
- Test provenance and version information.

Report actual test results. Never invent passing results.
---
name: python-engineering
description: Apply reliable Python engineering practices to MethodMarker.
---

# Python Engineering

Before implementation:
- Inspect the project structure and pyproject.toml.
- Follow existing naming and architectural conventions.
- Inspect callers and tests.
- Prefer small, focused changes.

Implementation:
- Use clear types and explicit interfaces.
- Validate external inputs.
- Handle errors explicitly.
- Avoid hidden side effects.
- Avoid unnecessary dependencies.
- Keep business logic separate from infrastructure.
- Preserve backwards compatibility where possible.

Testing:
- Add targeted tests for changed behaviour.
- Include boundary and failure cases.
- Run relevant regression tests.
- Report actual commands and results.

Do not change teaching policy or mathematical content without human approval.
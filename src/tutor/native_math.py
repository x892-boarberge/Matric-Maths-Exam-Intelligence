"""Deterministic verification for MethodMarker.

Initial scope: factorised quadratic equations
of the form (x + a)(x - b) = 0.

No external API calls.
No learner database writes.
"""

import re
import random


QUESTION_ID = "2025_P1_Q1.1.1"

PROMPT_PATTERN = re.compile(
    r"^Solve for x:\s*"
    r"\(x\s*\+\s*(\d+)\)\s*"
    r"\(x\s*-\s*(\d+)\)\s*"
    r"=\s*0\.?$"
)


def verify_variant(variant):
    """Validate one variant against its mathematical structure."""

    variant_id = variant["variant_id"]

    a = variant["parameters"]["a"]
    b = variant["parameters"]["b"]

    if type(a) is not int or type(b) is not int:
        raise ValueError(f"{variant_id}: Invalid parameters")

    if a <= 0 or b <= 0:
        raise ValueError(f"{variant_id}: Unsupported parameters")

    prompt = variant["variant_question"]

    match = PROMPT_PATTERN.fullmatch(prompt.strip())

    if not match:
        raise ValueError(f"{variant_id}: Unsupported question format")

    if tuple(map(int, match.groups())) != (a, b):
        raise ValueError(f"{variant_id}: Prompt mismatch")

    roots = {-a, b}

    if roots == {-5, 2}:
        raise ValueError(f"{variant_id}: Official question duplicate")

    for root in roots:
        if (root + a) * (root - b) != 0:
            raise ValueError(f"{variant_id}: Invalid root")

    expected = f"x = {-a} or x = {b}"

    if variant["expected_answer"] != expected:
        raise ValueError(f"{variant_id}: Expected answer mismatch")

    if variant["expected"] != expected:
        raise ValueError(f"{variant_id}: Secondary answer mismatch")

    scheme = variant["step_scheme"]

    if len(scheme) != 2:
        raise ValueError(f"{variant_id}: Invalid marking scheme")

    if any(row["marks"] != 1 for row in scheme):
        raise ValueError(f"{variant_id}: Invalid mark allocation")

    marked_roots = set()

    for row in scheme:
        for form in row["forms"]:
            root_match = re.fullmatch(
                r"x\s*=\s*(-?\d+)",
                form.strip()
            )

            if not root_match:
                raise ValueError(
                    f"{variant_id}: Unsupported marking form"
                )

            marked_roots.add(int(root_match.group(1)))

    if marked_roots != roots:
        raise ValueError(f"{variant_id}: Marking roots mismatch")

    return {
        "variant_id": variant_id,
        "roots": sorted(roots),
        "marks": 2,
        "verified": True
    }


class VariantSelector:
    """Random selection from ten validated formative variants."""

    def __init__(self, variants, seed=None):

        if len(variants) != 10:
            raise ValueError("Exactly ten variants required")

        self._variants = {}
        root_pairs = set()

        for variant in variants:

            result = verify_variant(variant)

            variant_id = result["variant_id"]
            roots = tuple(result["roots"])

            if variant_id in self._variants:
                raise ValueError("Duplicate variant ID")

            if roots in root_pairs:
                raise ValueError("Duplicate mathematical question")

            root_pairs.add(roots)
            self._variants[variant_id] = dict(
                variant_id=variant_id,
                prompt=variant["variant_question"],
                marks=2
            )

        self._seen = set()
        self._random = random.Random(seed)

    def next_question(self):

        available = [
            key for key in self._variants
            if key not in self._seen
        ]

        if not available:
            return None

        selected = self._random.choice(available)

        self._seen.add(selected)

        return dict(self._variants[selected])

    @property
    def exhausted(self):
        return len(self._seen) == 10


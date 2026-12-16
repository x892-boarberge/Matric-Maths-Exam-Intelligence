"""Offline examination content discovery.

Initial release scope: 2020-2025.
Discovery does not establish mathematical correctness
or authorise content for learner delivery.
"""

import json
import re
from pathlib import Path
from collections import Counter

RELEASE_YEARS = tuple(range(2020, 2026))
RELEASE_PAPERS = ("P1", "P2")
MINIMUM_VARIANTS = 10

QUESTION_PATTERN = re.compile(
    r"(20\d{2})_(P[12])_Q(\d+(?:\.\d+)*)",
    re.IGNORECASE,
)


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def inspect_pool(path):

    data = load_json(path)

    records = (
        data if isinstance(data, list)
        else data.get("variants", [])
        if isinstance(data, dict)
        else []
    )

    if not isinstance(records, list):
        raise ValueError("Variants must be a list")

    issues = Counter()
    ids = set()

    for record in records:

        if not isinstance(record, dict):
            issues["invalid_record"] += 1
            continue

        variant_id = record.get("variant_id")

        if not isinstance(variant_id, str) or not variant_id:
            issues["missing_variant_id"] += 1

        elif variant_id in ids:
            issues["duplicate_variant_id"] += 1

        else:
            ids.add(variant_id)

        if not record.get("variant_question"):
            issues["unrecognised_question"] += 1

        if not (
            record.get("expected_answer")
            or record.get("expected")
        ):
            issues["unrecognised_answer"] += 1

        if not record.get("demonstration"):
            issues["unrecognised_demonstration"] += 1

        if not (
            record.get("step_scheme")
            or record.get("memo_marks")
        ):
            issues["unrecognised_marking"] += 1

    if len(records) < MINIMUM_VARIANTS:
        issues["below_minimum_variants"] += 1

    match = QUESTION_PATTERN.search(path.name)

    question_id = (
        f"{match[1]}_{match[2].upper()}_Q{match[3]}"
        if match else None
    )

    if not question_id:
        issues["unrecognised_question_identity"] += 1

    return {
        "question_id": question_id,
        "path": str(path),
        "variant_count": len(records),
        "unique_variant_ids": len(ids),
        "structural_issues": dict(issues),
        "mathematical_verification": "NOT_PERFORMED",
        "delivery_authorised": False,
    }


def discover_content(repository):

    repository = Path(repository).resolve()

    directory = (
        repository / "data" / "processed" / "tutor"
    )

    if not directory.is_dir():
        raise FileNotFoundError(directory)

    result = {
        "pools": [],
        "read_errors": [],
    }

    for path in sorted(directory.rglob("*_pool.json")):

        match = QUESTION_PATTERN.search(path.name)

        if not match:
            continue

        if int(match[1]) not in RELEASE_YEARS:
            continue

        try:
            result["pools"].append(inspect_pool(path))

        except Exception as error:
            result["read_errors"].append({
                "path": str(path),
                "error": str(error),
            })

    return result


def summarise_content(registry):

    summary = {}

    for year in reversed(RELEASE_YEARS):

        for paper in RELEASE_PAPERS:

            prefix = f"{year}_{paper}_"

            pools = [
                pool for pool in registry["pools"]
                if (pool["question_id"] or "").startswith(
                    prefix
                )
            ]

            summary[f"{year}_{paper}"] = {
                "pools": len(pools),
                "variants": sum(
                    pool["variant_count"] for pool in pools
                ),
                "structural_warnings": sum(
                    bool(pool["structural_issues"])
                    for pool in pools
                ),
                "delivery_authorised": False,
            }

    return summary

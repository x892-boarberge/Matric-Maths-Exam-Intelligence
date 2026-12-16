"""
MethodMarker Variant Quality System
MM-VQS-01: Structural inventory.

Read-only examination variant inspection.
No generators, databases, LLMs or project imports.
"""

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MINIMUM = 10
TARGET = 30

FAMILY_PATTERN = re.compile(
    r"^(20\d{2})_(P[12])_Q(\d+(?:[._]\d+)*)_pool"
)


def worktrees():
    result = subprocess.run(
        ["git", "worktree", "list", "--porcelain"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    paths = [
        Path(line[len("worktree "):])
        for line in result.stdout.splitlines()
        if line.startswith("worktree ")
    ]

    return sorted(set(paths))


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def fingerprint(value):
    encoded = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def first_present(record, keys):
    for key in keys:
        if key not in record:
            continue

        value = record[key]

        if value is not None and value != "" and value != []:
            return value

    return None


def family_from_filename(path):
    match = FAMILY_PATTERN.match(path.name)

    if not match:
        return None

    year, paper, number = match.groups()

    return f"{year}_{paper}_Q{number.replace('_', '.')}"


def inspect_pool(path, root, category):
    result = {
        "worktree": str(root),
        "path": str(path.relative_to(root)),
        "category": category,
        "family": family_from_filename(path),
        "records": 0,
        "issues": Counter(),
        "mark_totals": Counter(),
        "question_hashes": [],
        "parameter_hashes": [],
        "record_hashes": [],
        "status": "NOT_CERTIFIED",
    }

    try:
        payload = read_json(path)
    except Exception as exc:
        result["issues"]["read_error"] += 1
        result["error"] = str(exc)
        return result

    if isinstance(payload, list):
        variants = payload
    elif isinstance(payload, dict):
        variants = payload.get("variants")
    else:
        variants = None

    if not isinstance(variants, list):
        result["issues"]["unrecognised_pool_schema"] += 1
        return result

    result["records"] = len(variants)

    ids = Counter()
    questions = Counter()
    parameters = Counter()

    for variant in variants:
        if not isinstance(variant, dict):
            result["issues"]["invalid_record"] += 1
            continue

        result["record_hashes"].append(
            fingerprint(variant)
        )

        variant_id = variant.get("variant_id")

        if isinstance(variant_id, str) and variant_id.strip():
            ids[variant_id] += 1
        else:
            result["issues"]["missing_variant_id"] += 1

        question = first_present(
            variant,
            ("variant_question", "problem", "question", "prompt"),
        )

        if not isinstance(question, str) or not question.strip():
            result["issues"]["missing_question"] += 1
        else:
            normalised = re.sub(r"\s+", "", question)
            normalised = normalised.replace("\u2212", "-")

            question_hash = fingerprint(normalised)

            questions[question_hash] += 1
            result["question_hashes"].append(question_hash)

        answer = first_present(
            variant,
            ("expected_answer", "expected", "answer"),
        )

        if answer is None:
            result["issues"]["unrecognised_answer"] += 1

        working = first_present(
            variant,
            ("demonstration", "steps", "worked_solution", "solution"),
        )

        if working is None:
            result["issues"]["unrecognised_working"] += 1

        scheme = first_present(
            variant,
            ("step_scheme", "memo_marks", "marking_blueprint"),
        )

        if scheme is None:
            result["issues"]["unrecognised_marking"] += 1

        elif isinstance(scheme, list) and scheme:
            if all(
                isinstance(row, dict)
                and type(row.get("marks")) is int
                and row["marks"] >= 0
                for row in scheme
            ):
                groups = {}

                for row in scheme:
                    group = str(row.get("method_group", "A"))

                    groups[group] = (
                        groups.get(group, 0) + row["marks"]
                    )

                for total in groups.values():
                    result["mark_totals"][total] += 1
            else:
                result["issues"]["marking_requires_review"] += 1
        else:
            result["issues"]["marking_requires_review"] += 1

        params = variant.get("parameters")

        if isinstance(params, dict) and params:
            param_hash = fingerprint(params)

            parameters[param_hash] += 1
            result["parameter_hashes"].append(param_hash)
        else:
            result["issues"]["parameters_not_recognised"] += 1

        if not variant.get("skill_id"):
            result["issues"]["missing_skill_id"] += 1

    result["issues"]["duplicate_id_candidates"] = sum(
        n - 1 for n in ids.values() if n > 1
    )

    result["issues"]["duplicate_question_candidates"] = sum(
        n - 1 for n in questions.values() if n > 1
    )

    result["issues"]["duplicate_parameter_candidates"] = sum(
        n - 1 for n in parameters.values() if n > 1
    )

    result["unique_question_candidates"] = len(questions)
    result["unique_parameter_candidates"] = len(parameters)

    return result


def discover(root):
    active = root / "data" / "processed" / "tutor"
    archive = root / "reports"

    if active.exists():
        for path in sorted(active.rglob("*_pool.json")):
            yield path, "CONTENT_CANDIDATE"

    if archive.exists():
        for path in sorted(archive.rglob("*_pool*.json")):
            yield path, "ARCHIVED"


def main():
    results = []

    for root in worktrees():
        if not root.is_dir():
            print("UNAVAILABLE WORKTREE:", root)
            continue

        for path, category in discover(root):
            results.append(
                inspect_pool(path, root, category)
            )

    active = [
        r for r in results
        if r["category"] == "CONTENT_CANDIDATE"
    ]

    archived = [
        r for r in results
        if r["category"] == "ARCHIVED"
    ]

    families = {}

    for row in active:
        family = row["family"]

        if family:
            families.setdefault(family, []).append(row)

    print("=" * 72)
    print("METHODMARKER VARIANT QUALITY SYSTEM")
    print("MM-VQS-01 STRUCTURAL AUDIT")
    print("=" * 72)

    print("Content pool files:", len(active))
    print("Content raw records:", sum(r["records"] for r in active))
    print("Archived pool files:", len(archived))
    print("Archived raw records:", sum(r["records"] for r in archived))
    print("Recognised question families:", len(families))

    print("\n=== CONTENT BY QUESTION FAMILY ===")

    below_minimum = 0
    below_target = 0
    target_reached = 0

    for family, rows in sorted(families.items()):
        unique = set()

        for row in rows:
            unique.update(row["question_hashes"])

        count = len(unique)

        if count < MINIMUM:
            band = "BELOW_MINIMUM"
            below_minimum += 1
        elif count < TARGET:
            band = "BELOW_TARGET"
            below_target += 1
        else:
            band = "TARGET_REACHED"
            target_reached += 1

        print(
            f"{family:25s} "
            f"{count:4d} question candidates "
            f"{len(rows):3d} pool files "
            f"{band}"
        )

    print("\n=== COVERAGE SUMMARY ===")
    print("Below 10:", below_minimum)
    print("10 to 29:", below_target)
    print("30 or more:", target_reached)

    print("\n=== STRUCTURAL REVIEW FLAGS ===")

    totals = Counter()

    for row in active:
        totals.update(row["issues"])

    for issue, count in totals.most_common():
        if count:
            print(f"{issue:40s} {count:7d}")

    print("\n=== POOLS REQUIRING REVIEW ===")

    for row in results:
        issues = {
            k: v for k, v in row["issues"].items() if v
        }

        if issues:
            print(row["category"], row["worktree"], row["path"])
            print("  ", json.dumps(issues, sort_keys=True))

    print("\n=== ARCHIVED QUESTION INVENTORY ===")

    for row in archived:
        print(
            row["family"],
            row["records"],
            row["path"],
        )

    print("\n=== UNRECOGNISED FAMILY FILENAMES ===")

    for row in results:
        if row["family"] is None:
            print(row["worktree"], row["path"])

    print("\nMATHEMATICAL CERTIFICATION: NOT PERFORMED")
    print("OFFICIAL MARKING EQUIVALENCE: NOT PERFORMED")
    print("TEACHING VALIDATION: NOT PERFORMED")
    print("EMPIRICAL VALIDATION: NOT PERFORMED")


if __name__ == "__main__":
    main()

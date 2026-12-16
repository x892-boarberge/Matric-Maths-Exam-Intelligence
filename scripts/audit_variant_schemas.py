"""MM-VQS-02A: Offline schema and pool identity census."""

import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    output = subprocess.check_output(
        ["git", "worktree", "list", "--porcelain"],
        cwd=ROOT,
        text=True,
    )

    roots = [
        Path(line[9:])
        for line in output.splitlines()
        if line.startswith("worktree ")
    ]

    copies = defaultdict(list)
    schemas = Counter()
    samples = {}
    errors = []
    raw_records = 0
    unique_file_records = 0

    for root in roots:
        directory = root / "data" / "processed" / "tutor"

        if not directory.is_dir():
            errors.append((str(root), "Content directory unavailable"))
            continue

        for path in sorted(directory.rglob("*_pool.json")):
            try:
                raw = path.read_bytes()
                key = digest(raw)
                copies[key].append(str(path))

                payload = json.loads(raw.decode("utf-8-sig"))

                records = (
                    payload if isinstance(payload, list)
                    else payload.get("variants")
                    if isinstance(payload, dict)
                    else None
                )

                if not isinstance(records, list):
                    errors.append((str(path), "Unknown pool schema"))
                    continue

                raw_records += len(records)

                # Count byte-identical files only once.
                if len(copies[key]) > 1:
                    continue

                unique_file_records += len(records)

                for index, record in enumerate(records):
                    if not isinstance(record, dict):
                        errors.append((
                            str(path),
                            f"Non-object record at {index}"
                        ))
                        continue

                    signature = tuple(
                        sorted(
                            (name, type(value).__name__)
                            for name, value in record.items()
                        )
                    )

                    schemas[signature] += 1

                    if signature not in samples:
                        samples[signature] = {
                            "path": str(path),
                            "index": index,
                            "pool_metadata": {
                                k: v for k, v in payload.items()
                                if k != "variants"
                            } if isinstance(payload, dict) else {},
                            "record": record,
                        }

            except (OSError, ValueError, TypeError) as exc:
                errors.append((str(path), str(exc)))

    print("=" * 72)
    print("METHODMARKER MM-VQS-02A")
    print("=" * 72)

    print("Worktrees:", len(roots))
    print("Pool file locations:", sum(map(len, copies.values())))
    print("Distinct file hashes:", len(copies))
    print("Raw records:", raw_records)
    print("Records after identical-file deduplication:",
          unique_file_records)
    print("Distinct record schemas:", len(schemas))
    print("Read/schema errors:", len(errors))

    for number, (signature, count) in enumerate(
        schemas.most_common(), 1
    ):
        print(f"\n=== SCHEMA {number:03d} ===")
        print("Records:", count)
        print("Fields and types:")
        for field, kind in signature:
            print(f"  {field}: {kind}")

        print("Representative source record:")
        print(json.dumps(
            samples[signature],
            indent=2,
            ensure_ascii=True,
        ))

    print("\n=== IDENTICAL FILE COPIES ===")

    for key, paths in copies.items():
        if len(paths) > 1:
            print(key, "Copies:", len(paths))
            for path in paths:
                print(" ", path)

    print("\n=== ERRORS ===")
    for path, error in errors:
        print(path, error)

    print("\nMATHEMATICAL VERIFICATION: NOT PERFORMED")
    print("CONTENT APPROVAL: UNCHANGED")
    print("SOURCE POOLS: UNCHANGED")


if __name__ == "__main__":
    main()

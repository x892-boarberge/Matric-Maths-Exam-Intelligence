"""Stage exactly ten evidence-eligible variants per item, NEVER activate them.

Read an actual all-pool audit, verify exact input bytes, and coordinate linked
subquestions by their common variant_set_id. A successful selection is still
only a candidate: authoritative source and signature gates remain separate.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]


def digest(raw):
    return sha256(raw).hexdigest()


def complete(item):
    return bool(item.get("step_scheme") and item.get("demonstration")
                and item.get("alternative_working") and item.get("misconception_examples")
                and all(x.get("expected_misconception_id") and len(x.get("working", [])) >= 2
                        for x in item["misconception_examples"]))


def selection_key(item):
    return item.get("variant_set_id") or item["variant_id"]


def group_key(qid, items):
    keys = {re.sub(r"_\d+$", "", (x.get("variant_set_id") or "")) for x in items}
    if len(keys) == 1 and "" not in keys:
        return next(iter(keys))
    return qid


def rank_diverse(items, count=10):
    """Maximize numerical parameter separation after covering error patterns.

    Ties use stable IDs. This is an explicit reproducible educational-diversity
    proxy, not an assertion of externally validated item difficulty.
    """
    ids = sorted(items)
    if len(ids) < count:
        raise ValueError("fewer than ten eligible linked sets")
    features = {}
    patterns = {}
    for key in ids:
        features[key] = {}
        patterns[key] = set()
        for qid, item in items[key].items():
            for name, value in (item.get("parameters") or {}).items():
                if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value):
                    features[key][(qid, name)] = float(value)
            patterns[key].update((qid, x["expected_misconception_id"])
                                 for x in item["misconception_examples"])
    columns = sorted(set.intersection(*(set(v) for v in features.values())))
    bounds = {c: (min(features[k][c] for k in ids), max(features[k][c] for k in ids))
              for c in columns}
    varying = [c for c in columns if bounds[c][0] != bounds[c][1]]
    def distance(a, b):
        if not varying:
            return abs(ids.index(a) - ids.index(b)) / max(len(ids)-1, 1)
        return sum(abs(features[a][c] - features[b][c]) / (bounds[c][1] - bounds[c][0])
                   for c in varying) / len(varying)
    chosen = []
    covered = set()
    while len(chosen) < count:
        remaining = [k for k in ids if k not in chosen]
        best = max(remaining, key=lambda k: (
            len(patterns[k] - covered),
            min((distance(k, other) for other in chosen), default=0),
            len(patterns[k]),
        ))
        chosen.append(best)
        covered.update(patterns[best])
    return sorted(chosen)


def stage(audit, output, candidate_dir, root=ROOT):
    groups = defaultdict(dict)
    manifest = {"policy": "exactly ten; evidence-eligible; linked-set consistent; max-min numerical diversity",
                "activation": "none; signed source and approval gates remain mandatory",
                "selections": {}, "blocked": {}}
    for qid, record in sorted(audit["pools"].items()):
        path = root / "data/processed/tutor/variant_pools" / record["file"]
        if path.name != record["file"]:
            raise ValueError("unsafe pool filename")
        raw = path.read_bytes()
        if digest(raw) != record.get("sha256"):
            raise ValueError(f"stale audit for {qid}")
        payload = json.loads(raw.decode("utf-8-sig"))
        items = payload.get("variants", []) if isinstance(payload, dict) else payload
        # Fail closed on incomplete pool identity, fixture failures, missing
        # methods, or lack of exact item-level evidence. Do not select unsafe
        # variants just to reach ten.
        if record.get("failures") or any(not complete(x) for x in items) or any(
            record.get("counts", {}).get(name, 0) != len(items)
            for name in ("variants_exact_identity", "variants_with_misconception_fixtures",
                         "demonstration_full_no_diagnosis", "alternative_full_no_diagnosis",
                         "correct_final_no_false_diagnosis")
        ) or len(items) < 10:
            manifest["blocked"][qid] = "insufficient complete pool-level behavioural evidence"
            continue
        key = group_key(qid, items)
        keyed = {selection_key(x): x for x in items}
        if len(keyed) != len(items):
            manifest["blocked"][qid] = "duplicate linked selection identity"
            continue
        groups[key][qid] = (record, payload, keyed)
    for group, records in sorted(groups.items()):
        common = set.intersection(*(set(x[2]) for x in records.values()))
        if len(common) < 10:
            for qid in records:
                manifest["blocked"][qid] = "fewer than ten common validated linked sets"
            continue
        selected = rank_diverse({key: {qid: value[2][key] for qid, value in records.items()}
                                 for key in common})
        for qid, (record, payload, keyed) in sorted(records.items()):
            retained = [keyed[key] for key in selected]
            candidate = {**payload, "variants": retained} if isinstance(payload, dict) else retained
            candidate_raw = (json.dumps(candidate, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            # Preserve an already ten-item exact pool, including byte conventions.
            original = root / "data/processed/tutor/variant_pools" / record["file"]
            if len(keyed) == 10 and list(keyed.values()) == retained:
                candidate_raw = original.read_bytes()
            target = candidate_dir / record["file"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(candidate_raw)
            manifest["selections"][qid] = {
                "group": group, "source_file": record["file"], "source_sha256": record["sha256"],
                "candidate_sha256": digest(candidate_raw), "current_authorization": record["authorization"],
                "retained_variant_ids": [x["variant_id"] for x in retained],
                "excluded_variant_ids": sorted(x["variant_id"] for k, x in keyed.items() if k not in selected),
                "linked_set_ids": selected, "source_count": len(keyed), "candidate_count": 10,
            }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)+"\n", encoding="utf-8")
    return manifest


def materialize_manifest(manifest, candidate_dir, root=ROOT):
    """Recreate the exact audited ten-item files from the committed manifest.

    A manifest is not release authorization. Verify all input and output hashes
    before creating any staged file. Do not modify operational pool bytes.
    """
    active = (root / "data/processed/tutor/variant_pools").resolve()
    candidate_dir = candidate_dir.resolve()
    if candidate_dir == active or active in candidate_dir.parents:
        raise ValueError("cannot materialize into the operational pool directory")
    verified = {}
    for qid, row in sorted(manifest["selections"].items()):
        filename = row["source_file"]
        if Path(filename).name != filename or filename in verified:
            raise ValueError("unsafe or duplicate source filename")
        raw = (active / filename).read_bytes()
        if digest(raw) != row["source_sha256"]:
            raise ValueError(f"stale source for {qid}")
        payload = json.loads(raw.decode("utf-8-sig"))
        items = payload.get("variants", []) if isinstance(payload, dict) else payload
        keyed = {item["variant_id"]: item for item in items}
        retained_ids = row["retained_variant_ids"]
        excluded_ids = row["excluded_variant_ids"]
        if (len(retained_ids) != 10 or len(set(retained_ids)) != 10
                or len(keyed) != len(items) or len(items) != row["source_count"]
                or set(retained_ids) & set(excluded_ids)
                or set(retained_ids) | set(excluded_ids) != set(keyed)):
            raise ValueError(f"invalid ten-item identity contract for {qid}")
        retained = [keyed[key] for key in retained_ids]
        if [selection_key(item) for item in retained] != row["linked_set_ids"]:
            raise ValueError(f"linked-set identity mismatch for {qid}")
        candidate = {**payload, "variants": retained} if isinstance(payload, dict) else retained
        candidate_raw = (json.dumps(candidate, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if len(items) == 10 and items == retained:
            candidate_raw = raw
        if digest(candidate_raw) != row["candidate_sha256"]:
            raise ValueError(f"candidate hash mismatch for {qid}")
        verified[filename] = candidate_raw
    candidate_dir.mkdir(parents=True, exist_ok=True)
    for filename, raw in verified.items():
        target = candidate_dir / filename
        if target.resolve().parent != candidate_dir:
            raise ValueError("unsafe staged file destination")
        target.write_bytes(raw)
    return len(verified)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--audit", type=Path)
    source.add_argument("--from-manifest", type=Path)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--staging", type=Path, required=True)
    args = p.parse_args()
    active = (ROOT / "data/processed/tutor/variant_pools").resolve()
    for path in ([args.manifest.resolve()] if args.manifest else []) + [args.staging.resolve()]:
        if path == active or active in path.parents:
            p.error("staging must never write to the operational pool directory")
    if args.from_manifest:
        n = materialize_manifest(json.loads(args.from_manifest.read_text(encoding="utf-8")), args.staging)
        print(f"{n} exact ten-item files materialized; no authorization changes")
        return
    if not args.manifest:
        p.error("--audit requires --manifest output")
    manifest = stage(json.loads(args.audit.read_text(encoding="utf-8")), args.manifest, args.staging)
    print(f'{len(manifest["selections"])} ten-item candidates; {len(manifest["blocked"])} blocked; no authorization changes')


if __name__ == "__main__":
    main()

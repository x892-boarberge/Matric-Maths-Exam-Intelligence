"""Read-only presentation inventory audit for MethodMarker."""
import ast
import csv
from pathlib import Path

def inventory(root):
    root = Path(root)
    with (root / "data/processed/tutor/presentation_rules_v1.csv").open(encoding="utf-8-sig", newline="") as f:
        ids = [r["rule_id"] for r in csv.DictReader(f)]
    tree = ast.parse((root / "src/tutor/presentation_matcher.py").read_text(encoding="utf-8"))
    mapping = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "_RULE_PREDICATES" for t in n.targets))
    wired = {ast.literal_eval(k) for k in mapping.keys}
    return {"count": len(ids), "unique": len(set(ids)), "wired": sorted(set(ids) & wired),
            "missing": sorted(set(ids) - wired), "extra": sorted(wired - set(ids))}

if __name__ == "__main__":
    import json, sys
    print(json.dumps(inventory(sys.argv[1]), indent=2))

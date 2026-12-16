"""Write the independently authored November 2024 P1 Q2 practice pools."""
from __future__ import annotations

import json
from pathlib import Path

from src.tutor.variants_2024_p1_q2 import generate_pools


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pools = generate_pools(count=30)
    for subquestion, variants in pools.items():
        path = OUT_DIR / f"2024_{subquestion}_pool.json"
        path.write_text(
            json.dumps(variants, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"{path.name}: {len(variants)} variants")


if __name__ == "__main__":
    main()

import json
from pathlib import Path

POOL = Path("data/processed/tutor/variant_pools")
pairs = ["1.1.1", "1.1.2", "1.1.3"]

for sub in pairs:
    p25 = POOL / f"{sub}_pool.json"
    p24 = POOL / f"2024_{sub}_pool.json"
    if not p25.exists() or not p24.exists():
        print(f"{sub}: MISSING FILES")
        continue
    d25 = json.loads(p25.read_text(encoding="utf-8-sig"))
    d24 = json.loads(p24.read_text(encoding="utf-8-sig"))
    
    q25 = d25[0].get("variant_question", "?")
    q24 = d24[0].get("variant_question", "?")
    same = q25 == q24
    
    print(f"{sub}: {'IDENTICAL (BAD)' if same else 'DIFFERENT (OK)'}")
    if not same:
        print(f"  2025 v01: {q25[:75]}")
        print(f"  2024 v01: {q24[:75]}")
    print()

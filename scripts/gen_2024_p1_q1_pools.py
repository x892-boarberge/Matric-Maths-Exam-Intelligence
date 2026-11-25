"""Generate 2024 P1 Q1 variant pools (year-prefixed, 2025 untouched)."""
import sys, json
sys.path.insert(0, '.')

from pathlib import Path
import src.tutor.analogue_generators as ag

OUT_DIR = Path("data/processed/tutor/variant_pools")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Map: sub_id -> (function_name, count, seed)
# Use seed=2024 to get DIFFERENT variants from 2025 (which used seed=11, seed=102, etc.)
GEN_MAP = {
    "1.1.1": ("gen_quadratic_factored",              30, 2024),
    "1.1.2": ("gen_quadratic_formula",               30, 2024),
    "1.1.3": ("gen_quadratic_inequality",            30, 2024),
    "1.1.4": ("gen_exponential_quadratic",           30, 2024),
    "1.1.5": ("gen_surd_equation_s1",                30, 2024),
    "1.2":   ("gen_simultaneous_linear_quadratic",   30, 2024),
    "1.3":   ("gen_proof_integer",                   30, 2024),
}

# First, inspect one generator's output shape
print("=== Inspecting gen_quadratic_factored output ===")
sample = ag.gen_quadratic_factored(count=2, seed=2024)
print(f"Type: {type(sample).__name__}")
if isinstance(sample, list) and sample:
    print(f"List of {len(sample)} items")
    print(f"Item type: {type(sample[0]).__name__}")
    if isinstance(sample[0], dict):
        print(f"Keys: {list(sample[0].keys())}")
        print(f"Sample item 0: {json.dumps(sample[0], indent=2)[:400]}")
elif isinstance(sample, dict):
    print(f"Dict keys: {list(sample.keys())}")
    print(f"Sample: {json.dumps(sample, indent=2)[:400]}")
print()

# Now generate all pools
print("=== Generating 2024 pools ===")
results = []
for sub_id, (fn_name, count, seed) in GEN_MAP.items():
    if not hasattr(ag, fn_name):
        print(f"  SKIP {sub_id}: {fn_name} not found")
        continue
    fn = getattr(ag, fn_name)
    try:
        pool = fn(count=count, seed=seed)
    except Exception as e:
        print(f"  FAIL {sub_id}: {type(e).__name__}: {e}")
        continue

    # Normalize to a list of dicts
    if isinstance(pool, dict) and "variants" in pool:
        variants = pool["variants"]
    elif isinstance(pool, list):
        variants = pool
    else:
        print(f"  SKIP {sub_id}: unknown return shape ({type(pool).__name__})")
        continue

    out_path = OUT_DIR / f"2024_{sub_id}_pool.json"
    out_path.write_text(json.dumps(variants, indent=2, ensure_ascii=False), encoding="utf-8")
    n = len(variants)
    kb = out_path.stat().st_size / 1024
    print(f"  ✓ {sub_id}: {n} variants → {out_path.name} ({kb:.1f} KB)")
    results.append((sub_id, n))

print(f"\n=== Summary ===")
print(f"Pools generated: {len(results)}/7")
print(f"Total variants: {sum(n for _, n in results)}")

# Confirm 2025 files untouched
print("\n=== 2025 files (should be unchanged) ===")
for sub_id in GEN_MAP.keys():
    p = OUT_DIR / f"{sub_id}_pool.json"
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        print(f"  {sub_id}_pool.json: {len(data)} variants (2025)")
    else:
        print(f"  {sub_id}_pool.json: MISSING")

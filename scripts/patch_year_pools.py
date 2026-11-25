"""Patch CLI to support year-specific variant pools with fallback."""
import sys, datetime
from pathlib import Path

target = Path("scripts/cli_tutor.py")
backup = target.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(target.read_bytes())
print(f"Backup: {backup}")

src = target.read_text(encoding="utf-8")

if "pool_path_yr" in src:
    print("FATAL: patch already applied")
    sys.exit(1)

# Patch 1: Main loop (line ~942)
old_p1 = '''                    pool_path = ROOT / "data" / "processed" / "tutor" / "variant_pools" / f"{sub_id}_pool.json"'''
new_p1 = '''                    # Look for year-specific pool first, then fallback to generic
                    _year = problem.problem_id.split("_")[0]
                    _pool_path_yr = ROOT / "data" / "processed" / "tutor" / "variant_pools" / f"{_year}_{sub_id}_pool.json"
                    _pool_path_gen = ROOT / "data" / "processed" / "tutor" / "variant_pools" / f"{sub_id}_pool.json"
                    pool_path = _pool_path_yr if _pool_path_yr.exists() else _pool_path_gen'''

if old_p1 in src:
    src = src.replace(old_p1, new_p1, 1)
    print("Patch 1 applied: main loop supports year-prefixed pools")
else:
    print("WARN: main loop pool_path anchor not found")

# Patch 2: Variant loop (line ~1113)
old_p2 = '''            _pool_path = ROOT / "data" / "processed" / "tutor" / "variant_pools" / f"{_sub_id}_pool.json"'''
new_p2 = '''            # Look for year-specific pool first, then fallback to generic
            _year = problem.problem_id.split("_")[0]
            _pool_path_yr = ROOT / "data" / "processed" / "tutor" / "variant_pools" / f"{_year}_{_sub_id}_pool.json"
            _pool_path_gen = ROOT / "data" / "processed" / "tutor" / "variant_pools" / f"{_sub_id}_pool.json"
            _pool_path = _pool_path_yr if _pool_path_yr.exists() else _pool_path_gen'''

if old_p2 in src:
    src = src.replace(old_p2, new_p2, 1)
    print("Patch 2 applied: variant loop supports year-prefixed pools")
else:
    print("WARN: variant loop _pool_path anchor not found")

target.write_text(src, encoding="utf-8")

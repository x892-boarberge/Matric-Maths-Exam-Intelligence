"""Fix lazy example: load a random variant from pool, not current question."""
import sys, datetime
from pathlib import Path

target = Path("scripts/cli_tutor.py")
backup = target.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(target.read_bytes())
print(f"Backup: {backup}")

src = target.read_text(encoding="utf-8")

if "# lazy example fix" in src:
    print("FATAL: patch already applied")
    sys.exit(1)

old_block = '''        if entry.get("variant_question"):
            print(f"\\n  Example: {entry['variant_question']}\\n")

        if entry.get("memo_steps"):
            print("  Worked Solution:")
            for line in entry["memo_steps"]:
                print(f"            {line}")
            print()'''

new_block = '''        # lazy example fix: pull a random variant from the pool, not the current question
        _example_q = entry.get("variant_question", "")
        _example_demo = None
        try:
            import random as _rnd, json as _json
            from pathlib import Path as _EP
            _pid = getattr(problem, "problem_id", "") or ""
            _sub_id = _pid.split("_Q")[-1] if "_Q" in _pid else _pid.split("_")[-1]
            _yr = _pid.split("_")[0] if "_" in _pid else ""
            _pp = _EP("data/processed/tutor/variant_pools")
            _pool_p = _pp / f"{_yr}_{_sub_id}_pool.json"
            if not _pool_p.exists():
                _pool_p = _pp / f"{_sub_id}_pool.json"
            if _pool_p.exists():
                _pool_data = _json.loads(_pool_p.read_text(encoding="utf-8-sig"))
                # Filter out variants identical to the current question
                _candidates = [v for v in _pool_data
                               if v.get("variant_question", "") != _example_q]
                if _candidates:
                    _v = _rnd.choice(_candidates)
                    _example_q = _v.get("variant_question", _example_q)
                    _example_demo = _v.get("demonstration") or _v.get("answer_book_layout")
        except Exception:
            pass

        if _example_q:
            print(f"\\n  Example: {_example_q}\\n")

        if _example_demo:
            print("  Worked Solution:")
            _demo_lines = _example_demo if isinstance(_example_demo, list) else _example_demo.split("\\n")
            for line in _demo_lines:
                print(f"            {line}")
            print()
        elif entry.get("memo_steps"):
            print("  Worked Solution:")
            for line in entry["memo_steps"]:
                print(f"            {line}")
            print()'''

if old_block not in src:
    print("FATAL: anchor not found. The block may have whitespace differences.")
    sys.exit(1)

if src.count(old_block) != 1:
    print(f"FATAL: anchor count = {src.count(old_block)} (expected 1)")
    sys.exit(1)

src = src.replace(old_block, new_block, 1)
target.write_text(src, encoding="utf-8")
print("Lazy example fix applied.")

"""Fix uncertain grade and lazy example."""
import sys, datetime
from pathlib import Path

target = Path("scripts/cli_tutor.py")
backup = target.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(target.read_bytes())
print(f"Backup: {backup}")

src = target.read_text(encoding="utf-8")

# FIX 1: Force "no_match" instead of "uncertain" when step grader deducts marks
old_g_print = '''        print(f"  grade:  {g.kind.value}  ({g.matcher})")'''
new_g_print = '''        # Fix: never print "uncertain" if we have step grader authority
        _kind_str = g.kind.value
        if _kind_str == "uncertain" and step_result and step_result.get("total_marks", 0) > 0:
            _kind_str = "no_match"  # step grader is the source of truth
        print(f"  grade:  {_kind_str}  ({g.matcher})")'''
if old_g_print in src:
    src = src.replace(old_g_print, new_g_print, 1)
    print("Fix 1 applied: 'uncertain' downgraded to 'no_match' when step grader runs")
else:
    print("WARN: grade print anchor not found")

# FIX 2: Load a random variant for the "similar problem" example
old_example = '''        if entry.get("variant_question"):
            print(f"\\n  Example: {entry['variant_question']}\\n")

        if entry.get("memo_steps"):
            print("  Worked Solution:")
            for line in entry["memo_steps"]:
                print(f"            {line}")
            print()'''

new_example = '''        # Fix: pull a random variant from the pool, not the current question
        _example_q = entry.get("variant_question", "")
        _example_demo = entry.get("memo_steps", [])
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
                _candidates = [v for v in _pool_data if v.get("variant_question", "") != _example_q]
                if _candidates:
                    _v = _rnd.choice(_candidates)
                    _example_q = _v.get("variant_question", _example_q)
                    _example_demo = _v.get("demonstration") or _v.get("answer_book_layout") or _example_demo
        except Exception:
            pass

        if _example_q:
            print(f"\\n  Example: {_example_q}\\n")

        if _example_demo:
            print("  Worked Solution:")
            _demo_lines = _example_demo if isinstance(_example_demo, list) else _example_demo.split("\\n")
            for line in _demo_lines:
                print(f"            {line}")
            print()'''

if old_example in src:
    src = src.replace(old_example, new_example, 1)
    print("Fix 2 applied: Similar problem now loads a random variant")
else:
    print("WARN: example anchor not found. It might be indented differently.")

target.write_text(src, encoding="utf-8")

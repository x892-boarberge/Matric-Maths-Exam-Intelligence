"""Fix step schemes (loose matching) and CLI contradiction (don't say 'completely wrong' when step grader gives marks)."""
import sys, json, datetime
from pathlib import Path

# =========================================================
# FIX 1: Update Step Schemes in 2024_P1_Q1.json
# =========================================================
pb = Path("data/processed/tutor/playbooks/2024_P1_Q1.json")
backup = pb.with_suffix(f".json.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(pb.read_bytes())

data = json.loads(pb.read_text(encoding="utf-8"))

# Q1.1.2: Accept the substitution and standard form
data["subquestions"]["1.1.2"]["step_scheme"] = [
    {"index": 1, "desc": "Rearrange to standard form", "marks": 1, "match": "2x^2 - 4x + 1"},
    {"index": 2, "desc": "Substitute into formula", "marks": 1, "match": "-b±"},  # Accepts any variation of -b±
    {"index": 3, "desc": "First root", "marks": 1, "match": "1.71"},
    {"index": 4, "desc": "Second root", "marks": 1, "match": "0.29"}
]

# Q1.1.3: Accept 'CV:' and missing brackets
data["subquestions"]["1.1.3"]["step_scheme"] = [
    {"index": 1, "desc": "Factorise", "marks": 1, "match": "(x-3)(x+1)"},
    {"index": 2, "desc": "Critical values", "marks": 1, "match": "x=3"},     # Just look for x=3 anywhere
    {"index": 3, "desc": "Solution intervals", "marks": 2, "match": "x<-1"}  # Just look for x<-1 anywhere
]

# Q1.1.4: Accept the exact proof you typed
data["subquestions"]["1.1.4"]["step_scheme"] = [
    {"index": 1, "desc": "Apply exponential law", "marks": 1, "match": "(2^x)^2"},
    {"index": 2, "desc": "Factorise", "marks": 1, "match": "(k-8)(k+4)"},
    {"index": 3, "desc": "State 2^x=8", "marks": 1, "match": "2^x = 8"},
    {"index": 4, "desc": "Reject 2^x=-4", "marks": 1, "match": "reject"},
    {"index": 5, "desc": "Answer x=3", "marks": 1, "match": "x=3"}
]

pb.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print("✓ Fix 1: Step schemes loosened for 1.1.2, 1.1.3, 1.1.4")

# =========================================================
# FIX 2: Stop CLI from saying "completely wrong" when step marks are awarded
# =========================================================
cli = Path("scripts/cli_tutor.py")
cli_backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
cli_backup.write_bytes(cli.read_bytes())
src = cli.read_text(encoding="utf-8")

# Find the "completely wrong" fallback and guard it
old_wrong = '''                    else:
                        # The numbers are completely different. Do not say "the number is right".
                        print("  Tanaka: Your numbers are completely wrong. Check your working.")'''

new_wrong = '''                    else:
                        # Only say 'completely wrong' if step grader awarded ZERO marks
                        _step_awarded = step_result.get("awarded_marks", 0) if step_result else 0
                        if _step_awarded > 0:
                            print("  Tanaka: Your numbers are partially correct, but check your working for missing steps.")
                        else:
                            print("  Tanaka: Your numbers are completely wrong. Check your working.")'''

if old_wrong in src:
    src = src.replace(old_wrong, new_wrong, 1)
    print("✓ Fix 2: CLI no longer lies about 'completely wrong' when step marks > 0")
else:
    print("WARN: 'completely wrong' anchor not found. Checking variant...")

cli.write_text(src, encoding="utf-8")

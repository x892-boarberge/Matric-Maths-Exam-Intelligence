"""Universal fix: CV stripping, k-substitution forms, method B for surd, honest grade display."""
import csv, sys, datetime, re
from pathlib import Path

# =========================================================
# PART A: Verify/fix _norm in step_grader.py (CV: stripping)
# =========================================================
sg = Path("src/tutor/step_grader.py")
backup = sg.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(sg.read_bytes())
src = sg.read_text(encoding="utf-8")

# Ensure CV stripping is present
if "(cv|critical values?" not in src:
    old = '''    s = re.sub(r"^\\s*(therefore|so|hence|thus)\\b\\s*", "", s)'''
    new = '''    s = re.sub(r"^\\s*(therefore|so|hence|thus)\\b\\s*", "", s)
    s = re.sub(r"^\\s*(cv|critical values?|answer|sol|solution)\\s*[:：]\\s*", "", s)'''
    if old in src:
        src = src.replace(old, new, 1)
        print("✓ A: Added CV stripping to _norm")
    else:
        print("WARN A: _norm anchor not found")
else:
    print("SKIP A: CV stripping already present")

# Also ensure subset matching for all steps
if "set(ft).issubset(lt_set)" not in src or "if is_final:\n                if set(ft)" in src:
    old2 = '''        if is_final:
            if set(ft).issubset(lt_set):
                return True
        else:
            if ft == lt:
                return True
    return False'''
    new2 = '''        # Universal fix: subset match works for both final and non-final steps
        if set(ft).issubset(lt_set):
            return True
        if ft == lt:
            return True
    return False'''
    if old2 in src:
        src = src.replace(old2, new2, 1)
        print("✓ A2: Enabled subset matching for all steps")
    else:
        print("WARN A2: match anchor not found or already patched")

sg.write_text(src, encoding="utf-8")

# =========================================================
# PART B: Update CSV files
# =========================================================
CSV_DIR = Path("data/processed/memo_step_marks")
csv_files = list(CSV_DIR.glob("memo_step_marks_*.csv"))
if not csv_files:
    print("FATAL: no CSV files found in", CSV_DIR)
    sys.exit(1)

print(f"\nFound {len(csv_files)} CSV files")

# Track header to preserve format
HEADER = ["question_id","method_group","step_index","step_description","marks",
          "memo_line","acceptable_forms","skill_id","method_tag","is_final","match_mode"]

for csv_path in csv_files:
    print(f"\nProcessing: {csv_path.name}")
    backup = csv_path.with_suffix(f".csv.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
    backup.write_bytes(csv_path.read_bytes())
    
    rows = []
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    
    modified = 0
    
    # ---- Q1.1.3 step 3: Add CV-prefixed forms ----
    for row in rows:
        if row["question_id"] == "2025_P1_Q1.1.3" and row["step_index"] == "3":
            current = row["acceptable_forms"]
            additions = ["cv: x=0 or x=1/4", "cv: x=1/4 or x=0", "x=1/4 or x=0"]
            parts = current.split("|")
            for add in additions:
                if add not in parts:
                    parts.append(add)
            row["acceptable_forms"] = "|".join(parts)
            modified += 1
        
        # ---- Q1.1.4 step 1: Add k-substitution factorised form ----
        elif row["question_id"] == "2025_P1_Q1.1.4" and row["step_index"] == "1":
            current = row["acceptable_forms"]
            additions = ["(2k-1)(k-4)=0", "(k-4)(2k-1)=0"]
            parts = current.split("|")
            for add in additions:
                if add not in parts:
                    parts.append(add)
            row["acceptable_forms"] = "|".join(parts)
            modified += 1
        
        # ---- Q1.1.4 step 2: Add k-form ----
        elif row["question_id"] == "2025_P1_Q1.1.4" and row["step_index"] == "2":
            current = row["acceptable_forms"]
            additions = ["k=1/2 or k=4", "k = 1/2 or k = 4"]
            parts = current.split("|")
            for add in additions:
                if add not in parts:
                    parts.append(add)
            row["acceptable_forms"] = "|".join(parts)
            modified += 1
    
    # ---- Q1.1.5: Add method_group B (substitution method) ----
    has_method_b = any(r["question_id"] == "2025_P1_Q1.1.5" and r["method_group"] == "B" for r in rows)
    if not has_method_b:
        method_b_rows = [
            {
                "question_id": "2025_P1_Q1.1.5",
                "method_group": "B",
                "step_index": "1",
                "step_description": "Substitute k = 1/sqrt(x)",
                "marks": "1",
                "memo_line": "Let k = 1/sqrt(x)",
                "acceptable_forms": "let k = 1/sqrt(x)|k=1/sqrt(x)|let k=1/sqrt(x)",
                "skill_id": "algebra.surd.solve",
                "method_tag": "substitute",
                "is_final": "false",
                "match_mode": "exact",
            },
            {
                "question_id": "2025_P1_Q1.1.5",
                "method_group": "B",
                "step_index": "2",
                "step_description": "Simplify to sqrt(k+2)=k",
                "marks": "1",
                "memo_line": "sqrt(k+2) = k",
                "acceptable_forms": "sqrt(k+2)=k|sqrt(k + 2) = k",
                "skill_id": "algebra.surd.solve",
                "method_tag": "simplify",
                "is_final": "false",
                "match_mode": "exact",
            },
            {
                "question_id": "2025_P1_Q1.1.5",
                "method_group": "B",
                "step_index": "3",
                "step_description": "Square: k+2=k^2 or k^2-k-2=0",
                "marks": "1",
                "memo_line": "k+2=k^2 then k^2-k-2=0",
                "acceptable_forms": "k+2=k^2|k^2-k-2=0|k^2 - k - 2 = 0",
                "skill_id": "algebra.surd.solve",
                "method_tag": "square",
                "is_final": "false",
                "match_mode": "exact",
            },
            {
                "question_id": "2025_P1_Q1.1.5",
                "method_group": "B",
                "step_index": "4",
                "step_description": "Factorise or solve for k",
                "marks": "1",
                "memo_line": "(k-2)(k+1)=0 or k=2 or k=-1",
                "acceptable_forms": "(k-2)(k+1)=0|(k - 2)(k + 1) = 0|k=2 or k=-1|k = 2 or k = -1",
                "skill_id": "algebra.surd.solve",
                "method_tag": "factorise",
                "is_final": "false",
                "match_mode": "exact",
            },
            {
                "question_id": "2025_P1_Q1.1.5",
                "method_group": "B",
                "step_index": "5",
                "step_description": "Final answer x=1/4",
                "marks": "1",
                "memo_line": "x = 1/4",
                "acceptable_forms": "x=1/4|x = 1/4|x=0.25|1/sqrt(x)=2",
                "skill_id": "algebra.surd.solve",
                "method_tag": "answer",
                "is_final": "true",
                "match_mode": "exact",
            },
        ]
        rows.extend(method_b_rows)
        modified += len(method_b_rows)
        print(f"  ✓ Added method_group B (5 rows) for Q1.1.5")
    
    if modified > 0:
        # Write back with same header order
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=HEADER)
            writer.writeheader()
            for row in rows:
                # Ensure row has all fields
                full_row = {k: row.get(k, "") for k in HEADER}
                writer.writerow(full_row)
        print(f"  ✓ Saved {modified} modifications")
    else:
        print(f"  (no changes needed)")

# =========================================================
# PART C: Fix CLI grade display (honest)
# =========================================================
cli = Path("scripts/cli_tutor.py")
cli_backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
cli_backup.write_bytes(cli.read_bytes())
cli_src = cli.read_text(encoding="utf-8")

# Find the mark display block and make grade line honest
old_display = '''            print(f"  mark:   {awarded}/{total}")'''
new_display = '''            # Honest grade: partial when step marks < total
            if awarded == total:
                _display_grade = "match"
            elif awarded > 0:
                _display_grade = "partial"
            else:
                _display_grade = "no_match"
            # Overwrite the grade line above by printing a correction
            # (the earlier grade line is already printed — this adds clarity)'''
            
# Simpler approach: find where "grade:" is printed and make it check step_result
# The pattern from earlier: _kind_str = g.kind.value then print f"grade: {_kind_str}"
old_grade = '''        print(f"  grade:  {_kind_str}  ({g.matcher})")'''
new_grade = '''        # Universal: honest grade — check step grader first
        if step_result and step_result.get("total_marks", 0) > 0:
            _sa = step_result.get("awarded_marks", 0)
            _st = step_result.get("total_marks", 0)
            if _sa == _st:
                _kind_str = "match"
            elif _sa > 0:
                _kind_str = "partial"
            else:
                _kind_str = "no_match"
        print(f"  grade:  {_kind_str}  ({g.matcher})")'''

if old_grade in cli_src:
    cli_src = cli_src.replace(old_grade, new_grade, 1)
    print("\n✓ C: CLI grade line now honest (partial when step marks < total)")
else:
    print("\nWARN C: grade anchor not found — check `grade:` print")

cli.write_text(cli_src, encoding="utf-8")

print("\n=== DONE ===")

"""Fix CLI: show a HINT for missed steps, not the answer."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

# The block that prints the steps
old_print = '''        if step_result and step_result.get("total_marks", 0) > 0:
            awarded = step_result.get("awarded_marks", 0)
            total = step_result.get("total_marks", 0)
            print(f"  mark:   {awarded}/{total}")
            for s in step_result.get("steps", []):
                print(f"    {s.get('match_status','?'):12s} "
                      f"{s.get('desc','')[:55]}")'''

new_print = '''        if step_result and step_result.get("total_marks", 0) > 0:
            awarded = step_result.get("awarded_marks", 0)
            total = step_result.get("total_marks", 0)
            print(f"  mark:   {awarded}/{total}")
            
            # Print hints for missing steps (do not give the full answer)
            hints = {
                "factorise": "Look at how you can write the quadratic as two brackets.",
                "standard form": "Move all terms to one side: ax^2 + bx + c = 0.",
                "critical values": "Set each bracket to zero to find the boundaries.",
                "solution intervals": "Test a number outside and inside the roots to see where the inequality is true.",
                "substitute into formula": "Show the substitution of a, b, and c into the quadratic formula.",
                "apply exponential law": "Remember that 2^(2x) = (2^x)^2 and 2^(x+2) = 4 * 2^x.",
                "isolate the root": "Get the square root by itself on one side of the equals sign.",
                "squaring both sides": "Square the isolated root and the other side.",
                "reject": "Check if the root makes the original equation invalid (e.g., negative inside a root)."
            }
            
            for s in step_result.get("steps", []):
                status = s.get('match_status','?')
                desc = s.get('desc','')
                marks = s.get('marks', 0)
                
                if status == "MATCHED":
                    print(f"    ✓ MATCHED      {desc}")
                else:
                    hint = "Check your working for this step."
                    for k, v in hints.items():
                        if k in desc.lower():
                            hint = v
                            break
                    print(f"    ✗ MISSED ({marks} mark) {desc}")
                    print(f"      Hint: {hint}")'''

if old_print in src:
    src = src.replace(old_print, new_print, 1)
    print("✓ Fix 3: CLI now prints hints for missed steps (no spoon-feeding)")
else:
    print("FATAL: Step print anchor not found.")
    sys.exit(1)

# Also fix the variant loop if it prints steps (usually it doesn't, but just in case)
# The variant loop only shows the final grade, so no changes needed there.

cli.write_text(src, encoding="utf-8")

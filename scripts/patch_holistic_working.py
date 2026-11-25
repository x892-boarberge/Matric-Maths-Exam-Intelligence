"""Add skill-specific M_INSUFFICIENT_WORKING_* teachings + dispatch."""
import sys, datetime
from pathlib import Path

# =========================================================
# Step 1: Add skill-specific teachings
# =========================================================
diag = Path("src/tutor/diagnosis.py")
backup = diag.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(diag.read_bytes())
print(f"Backup: {backup}")

src = diag.read_text(encoding="utf-8")

if '"M_INSUFFICIENT_WORKING__algebra.quadratic.solve"' in src:
    print("SKIP: skill-specific workings already added")
else:
    new_teachings = '''"M_INSUFFICIENT_WORKING__algebra.quadratic.solve": (
        "You wrote the answer, but you skipped the quadratic formula steps.\\n\\n"
        "  The examiner gives marks for the METHOD: 1 mark for standard form (ax^2 + bx + c = 0), 1 mark for correct substitution into the formula, then marks for each root.\\n"
        "  If you skip straight to the answer, you lose the method marks even when the answer is right.\\n\\n"
        "  Check your working: did you write out the equation in standard form, then substitute into x = (-b ± sqrt(b^2 - 4ac)) / 2a?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.quadratic.inequality": (
        "You wrote the answer, but you skipped the inequality reasoning.\\n\\n"
        "  The examiner gives marks for: 1 mark for factorising (or critical values), 1 mark for correct interval testing, 1 mark for the final inequality answer.\\n"
        "  Writing only the answer (e.g., 'x < -1 or x > 3') without showing how you found the critical values loses method marks.\\n\\n"
        "  Check your working: did you solve the equation first, draw a number line or parabola, then read off the interval?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.exponential.solve": (
        "You wrote the answer, but you skipped the exponential substitution.\\n\\n"
        "  The examiner gives marks for: 1 mark for the substitution (e.g., let k = 2^x), 1 mark for the resulting quadratic, 1 mark for solving it, and 1 mark for rejecting the invalid root.\\n"
        "  If you jump to the answer, you lose all of those method marks.\\n\\n"
        "  Check your working: did you introduce a substitution, solve the quadratic, and reject any root that would make the exponential negative?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.surd.solve": (
        "You wrote the answer, but you skipped the surd manipulation.\\n\\n"
        "  The examiner gives marks for: 1 mark for isolating the surd, 1 mark for squaring both sides, 1 mark for solving the resulting equation, 1 mark for rejecting any extraneous root.\\n"
        "  Skipping any step loses the method mark.\\n\\n"
        "  Check your working: did you isolate the surd, square both sides, solve, and test each root in the ORIGINAL equation?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.simultaneous.solve": (
        "You wrote the answer, but you skipped the substitution steps.\\n\\n"
        "  The examiner gives marks for: 1 mark for isolating one variable, 1 mark for substituting into the other equation, 1 mark for the resulting standard form, and then marks for each value of x and y.\\n"
        "  If you jump straight to the answer, you lose every method mark even if the answer is correct.\\n\\n"
        "  Check your working: did you isolate a variable, substitute, solve for both values, and give the final answer as coordinate pairs?"
    ),
    '''

    anchor = '"M_INVERSE_ALWAYS_LOG": ('
    if anchor in src:
        src = src.replace(anchor, new_teachings + anchor, 1)
        diag.write_text(src, encoding="utf-8")
        print("✓ Added 5 skill-specific missing-working teachings")
    else:
        print("FATAL: anchor not found")

# =========================================================
# Step 2: Override get_teaching to check skill-specific first
# =========================================================
src = diag.read_text(encoding="utf-8")

old_get = '''def get_teaching(rule_id):
    """Return full teaching text for a rule, or None if no lesson authored."""
    return TEACHINGS.get(rule_id)'''

new_get = '''def get_teaching(rule_id, skill_id=None):
    """Return full teaching text for a rule, or None if no lesson authored.
    
    If skill_id is provided, try the skill-specific variant first
    (e.g., M_INSUFFICIENT_WORKING__algebra.quadratic.solve),
    then fall back to the generic one.
    """
    if skill_id and rule_id:
        skill_key = f"{rule_id}__{skill_id}"
        if skill_key in TEACHINGS:
            return TEACHINGS[skill_key]
    return TEACHINGS.get(rule_id)'''

if old_get in src:
    src = src.replace(old_get, new_get, 1)
    diag.write_text(src, encoding="utf-8")
    print("✓ Updated get_teaching to accept skill_id")
else:
    print("WARN: get_teaching anchor not found (may already be updated)")

# =========================================================
# Step 3: Patch CLI to pass skill_id
# =========================================================
cli = Path("scripts/cli_tutor.py")
cli_backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
cli_backup.write_bytes(cli.read_bytes())

cli_src = cli.read_text(encoding="utf-8")

# Main loop
old_main = '''                    _lesson = get_teaching(misconception)'''
new_main = '''                    _lesson = get_teaching(misconception, getattr(problem, "skill_id", None))'''

if old_main in cli_src:
    cli_src = cli_src.replace(old_main, new_main, 1)
    print("✓ Main loop: passed skill_id")

# Variant loop
old_var = '''                                _lesson = get_teaching(_mid) if _mid else None'''
new_var = '''                                _lesson = get_teaching(_mid, getattr(problem, "skill_id", None)) if _mid else None'''

if old_var in cli_src:
    cli_src = cli_src.replace(old_var, new_var, 1)
    print("✓ Variant loop: passed skill_id")

cli.write_text(cli_src, encoding="utf-8")

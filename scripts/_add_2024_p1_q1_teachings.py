"""Step 3: Add 2024 P1 Q1-specific teachings."""
import sys, datetime
from pathlib import Path

target = Path("src/tutor/diagnosis.py")
backup = target.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(target.read_bytes())
print(f"Backup: {backup}")

src = target.read_text(encoding="utf-8")

if '"M_INEQ_TREATED_AS_EQUATION": (' in src:
    print("FATAL: 2024 Q1 teachings already exist.")
    sys.exit(1)

new_entries = '''"M_INCORRECT_SUBSTITUTION": (
        "You did not write the equation in standard form before substituting.\\n\\n"
        "  The quadratic formula only works when the equation is in the form ax^2 + bx + c = 0.\\n"
        "  If you have 2x^2 + 1 = 4x, you must first move the 4x to the left: 2x^2 - 4x + 1 = 0.\\n"
        "  Only then can you identify a = 2, b = -4, c = 1.\\n\\n"
        "  Check your working: did you set the equation to zero before using the formula?"
    ),
    "M_INEQ_TREATED_AS_EQUATION": (
        "You solved for x, but this is an inequality, not an equation.\\n\\n"
        "  When you factorise x^2 - 2x - 3 > 0, you find the critical values x = 3 and x = -1.\\n"
        "  But the answer is not 'x = 3 or x = -1'. The answer is an interval: x < -1 or x > 3.\\n"
        "  Draw a quick sketch of the parabola to see where it is above the x-axis.\\n\\n"
        "  Check your working: did you write your answer as an inequality (x < ... or x > ...)?"
    ),
    "M_EXP_LAW_MISAPPLIED": (
        "You applied the exponent laws incorrectly.\\n\\n"
        "  Remember: 2^(2x) = (2^x)^2, not 2^(x^2). And 2^(x+2) = 4 * 2^x, not 2^x + 4.\\n"
        "  When exponents add, they multiply: 2^(x+2) = 2^x * 2^2 = 4 * 2^x.\\n\\n"
        "  Check your working: did you expand the exponent rules correctly before substituting?"
    ),
    "M_EXTRANEOUS_ROOT_NOT_REJECTED": (
        "You found a root, but you did not check if it is valid.\\n\\n"
        "  When you square both sides of an equation (or multiply by a variable), you can introduce false roots.\\n"
        "  Always substitute your answers back into the ORIGINAL equation.\\n"
        "  If the original equation has a square root, the value inside the root cannot be negative, and the root itself cannot be negative.\\n\\n"
        "  Check your working: did you test both roots in the original equation?"
    ),
    '''

anchor = '"M_INVERSE_ALWAYS_LOG": ('
if anchor not in src:
    print("FATAL: TEACHINGS anchor not found")
    sys.exit(1)

src = src.replace(anchor, new_entries + anchor, 1)
target.write_text(src, encoding="utf-8")
print("4 teachings added for 2024 P1 Q1")

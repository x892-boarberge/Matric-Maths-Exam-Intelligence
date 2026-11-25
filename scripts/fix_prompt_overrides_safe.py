"""Restore question_loader.py from backup, then safely replace PROMPT_OVERRIDES."""
import sys, glob, datetime, os
from pathlib import Path

ql = Path("src/tutor/question_loader.py")

# Find the most recent backup
backups = sorted(glob.glob("src/tutor/question_loader.py.bak_*"))
if not backups:
    print("FATAL: No backup found. Cannot restore.")
    sys.exit(1)

latest_backup = backups[-1]
print(f"Restoring from: {latest_backup}")

# Safety backup of the current (corrupt) file
safety = ql.with_suffix(f".py.corrupt_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
safety.write_bytes(ql.read_bytes())
print(f"Saved corrupt copy: {safety}")

# Restore
ql.write_bytes(Path(latest_backup).read_bytes())
print(f"✓ Restored from backup")

# Verify it compiles
import py_compile
try:
    py_compile.compile(str(ql), doraise=True)
    print("✓ Restored file compiles cleanly")
except py_compile.PyCompileError as e:
    print(f"FATAL: Restored file still broken: {e}")
    sys.exit(1)

# Now apply the new overrides with SAFE brace matching
src = ql.read_text(encoding="utf-8")

# Find start
start = src.find("PROMPT_OVERRIDES = {")
if start == -1:
    print("FATAL: PROMPT_OVERRIDES not found")
    sys.exit(1)

# Brace-aware search for the closing } (ignores } inside strings)
def find_dict_end(text, start_idx):
    depth = 0
    in_string = False
    string_char = None
    escape = False
    for i in range(start_idx, len(text)):
        c = text[i]
        if escape:
            escape = False
            continue
        if c == "\\":
            escape = True
            continue
        if in_string:
            if c == string_char:
                in_string = False
            continue
        if c in ('"', "'"):
            in_string = True
            string_char = c
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1

end = find_dict_end(src, start)
if end == -1:
    print("FATAL: Could not find closing } of PROMPT_OVERRIDES")
    sys.exit(1)

print(f"PROMPT_OVERRIDES spans chars {start} to {end} ({end-start} chars)")

# New clean texts — all safe, no } characters inside
new_overrides = '''PROMPT_OVERRIDES = {
    ("2025", "1", "4", "4.1"): "Calculate the value of t. Point (3; t) lies on f(x) = log base 1/3 of x.",
    ("2025", "1", "4", "4.2"): "Write down the coordinates of A, the x-intercept of f.",
    ("2025", "1", "4", "4.3"): "Determine the equation of f-inverse, the inverse of f, in the form y = ...",
    ("2025", "1", "4", "4.4"): "Write down the equation of the asymptote of f-inverse.",
    ("2025", "1", "4", "4.5"): "Draw the graph of f-inverse on the axes provided. Indicate the intercepts with the axes, the coordinates of ONE other point, and the asymptotes.",
    ("2025", "1", "4", "4.6"): "h is obtained when f-inverse is translated 5 units to the right. Determine the y-values of h where x > 4.",
    ("2025", "1", "1", "1.1.1"): "Solve for x: (x+5)(x-2) = 0",
    ("2025", "1", "1", "1.1.2"): "Solve for x: 5x^2 + 2 = -9x (correct to TWO decimal places)",
    ("2025", "1", "1", "1.1.3"): "Solve for x: 8x^2 > 2x",
    ("2025", "1", "1", "1.1.4"): "Solve for x: 2 · 2^(2x) - 9 · 2^x + 4 = 0",
    ("2025", "1", "1", "1.1.5"): "Solve for x: sqrt(1/sqrt(x) + 2) = 1/sqrt(x)",
    ("2025", "1", "1", "1.2"): "Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2",
    ("2025", "1", "1", "1.3"): "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.",
    ("2024", "1", "1", "1.1.1"): "Solve for x: x(x - 3) = 0",
    ("2024", "1", "1", "1.1.2"): "Solve for x: 2x^2 + 1 = 4x (correct to TWO decimal places)",
    ("2024", "1", "1", "1.1.3"): "Solve for x: x^2 - 2x - 3 > 0",
    ("2024", "1", "1", "1.1.4"): "Solve for x: 2^(2x) - 2^(x+2) - 32 = 0",
    ("2024", "1", "1", "1.1.5"): "Solve for x: sqrt(-2x + 4) - x = 2",
    ("2024", "1", "1", "1.2"): "Solve for x and y simultaneously: x + y = -8 and xy = 15",
    ("2024", "1", "1", "1.3"): "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.",
}'''

new_src = src[:start] + new_overrides + src[end+1:]
ql.write_text(new_src, encoding="utf-8")
print(f"✓ Replaced PROMPT_OVERRIDES safely")

# Verify the new file compiles
try:
    py_compile.compile(str(ql), doraise=True)
    print("✓ New file compiles cleanly")
except py_compile.PyCompileError as e:
    print(f"FATAL: New file is broken: {e}")
    print(f"Corrupt copy preserved at: {safety}")
    sys.exit(1)

# Quick verification — can we import it?
try:
    from src.tutor.question_loader import PROMPT_OVERRIDES
    print(f"✓ Import successful. Overrides count: {len(PROMPT_OVERRIDES)}")
    for k in list(PROMPT_OVERRIDES.keys())[:3]:
        print(f"  {k}: {PROMPT_OVERRIDES[k][:60]}...")
except Exception as e:
    print(f"WARN: Import failed: {e}")

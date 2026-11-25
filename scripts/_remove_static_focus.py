"""Remove static tutor focus block (lines 2003-2091) via surgical line slicing.
Verifies boundaries before deletion. No anchor matching."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")
lines = src.split("\n")

# =========================================================
# SAFETY: Verify boundaries before deleting anything
# =========================================================
first_line = lines[2002]   # 1-indexed line 2003
last_line = lines[2090]    # 1-indexed line 2091
line_before = lines[2001]  # 1-indexed line 2002
line_after = lines[2091]   # 1-indexed line 2092

print(f"\n=== Boundary verification ===")
print(f"Line 2002 (before):  {line_before!r}")
print(f"Line 2003 (start):   {first_line!r}")
print(f"Line 2091 (end):     {last_line!r}")
print(f"Line 2092 (after):   {line_after!r}")

# Verify the start
if "# Drill display:" not in first_line:
    print(f"\nFATAL: Line 2003 doesn't match expected start.")
    print(f"       Expected '# Drill display: ...'")
    print(f"       Found:    {first_line!r}")
    sys.exit(1)

# Verify the end
if last_line.strip() != "pass":
    print(f"\nFATAL: Line 2091 doesn't match expected end.")
    print(f"       Expected 'pass' (with indent)")
    print(f"       Found:    {last_line!r}")
    sys.exit(1)

# Verify the line before is `sub_id = ...`
if "sub_id = subq.problem_id" not in line_before:
    print(f"\nFATAL: Line 2002 doesn't look right.")
    print(f"       Expected 'sub_id = subq.problem_id...'")
    print(f"       Found:    {line_before!r}")
    sys.exit(1)

print("\n✓ All boundaries verified. Safe to delete.")

# =========================================================
# DELETE lines 2003-2091 (0-indexed slice: [:2002] + [2091:])
# =========================================================
new_lines = lines[:2002] + lines[2091:]
deleted_count = len(lines) - len(new_lines)
print(f"✓ Deleted {deleted_count} lines (was {len(lines)}, now {len(new_lines)})")

# Verify the result looks right (sub_id followed by blank + print)
print(f"\n=== After deletion (context) ===")
for i in range(1998, min(2010, len(new_lines))):
    print(f"  {i+1:4d}: {new_lines[i]}")

cli.write_text("\n".join(new_lines), encoding="utf-8")
print(f"\n✓ Static block removed from {cli}")

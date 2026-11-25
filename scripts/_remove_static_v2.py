"""Remove static focus block by pattern matching — robust to line shifts."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")
lines = src.split("\n")

# =========================================================
# FIND: `# Drill display:` comment that starts the block
# =========================================================
start_idx = None
for i, ln in enumerate(lines):
    if "# Drill display:" in ln and "targeted drill" in ln:
        start_idx = i
        break

if start_idx is None:
    print("FATAL: '# Drill display:' comment not found")
    sys.exit(1)

print(f"Block starts at line {start_idx + 1}:")
print(f"  {lines[start_idx]!r}")

# =========================================================
# FIND: last `except Exception:` followed by `pass` after the start
# This is the OUTER except (the inner one has `_clean_text = ""`)
# =========================================================
except_idx = None
pass_idx = None
for i in range(start_idx + 1, min(start_idx + 150, len(lines))):
    ln = lines[i]
    if "except Exception:" in ln:
        # Check the next non-blank line is `pass`
        for j in range(i + 1, min(i + 5, len(lines))):
            if lines[j].strip():
                if lines[j].strip() == "pass":
                    except_idx = i
                    pass_idx = j
                break
        if except_idx is not None:
            break

if except_idx is None:
    print(f"FATAL: no 'except Exception:' followed by 'pass' found within 150 lines after start")
    print("Showing context from line", start_idx + 1, "to", min(start_idx + 100, len(lines)))
    for k in range(start_idx, min(start_idx + 100, len(lines))):
        print(f"  {k+1}: {lines[k]}")
    sys.exit(1)

print(f"\nBlock ends at line {pass_idx + 1}:")
print(f"  {lines[pass_idx]!r}")

# =========================================================
# VERIFY: line before start is `sub_id = ...` or blank
# =========================================================
line_before = lines[start_idx - 1] if start_idx > 0 else ""
line_after = lines[pass_idx + 1] if pass_idx + 1 < len(lines) else ""

print(f"\nContext:")
print(f"  BEFORE:  {line_before!r}")
print(f"  START:   {lines[start_idx]!r}")
print(f"  END:     {lines[pass_idx]!r}")
print(f"  AFTER:   {line_after!r}")

# Sanity: line_after should be blank or start with `print`
if not (line_after.strip() == "" or line_after.strip().startswith("print")):
    print(f"\nWARNING: Line after block is {line_after!r} — verify manually")
    resp = input("Continue anyway? [y/N]: ")
    if resp.lower() != "y":
        print("Aborted. Backup remains at:", backup)
        sys.exit(1)

# =========================================================
# DELETE: lines [start_idx : pass_idx+1]
# =========================================================
deleted_count = pass_idx - start_idx + 1
new_lines = lines[:start_idx] + lines[pass_idx + 1:]

print(f"\n✓ Deleting {deleted_count} lines (lines {start_idx+1} through {pass_idx+1})")
print(f"  File was {len(lines)} lines, now {len(new_lines)} lines")

# Show the result
print(f"\n=== After deletion (context around line {start_idx+1}) ===")
for k in range(max(0, start_idx - 3), min(start_idx + 8, len(new_lines))):
    print(f"  {k+1:4d}: {new_lines[k]}")

cli.write_text("\n".join(new_lines), encoding="utf-8")
print(f"\n✓ Static block removed")

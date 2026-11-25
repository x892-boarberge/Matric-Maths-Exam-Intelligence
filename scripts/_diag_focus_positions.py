"""Show exact static block and diagnosis block positions."""
from pathlib import Path

src = Path("scripts/cli_tutor.py").read_text(encoding="utf-8")
lines = src.split('\n')

# ===========================================
# STATIC FOCUS BLOCK (to remove)
# ===========================================
print("=" * 70)
print("STATIC FOCUS BLOCK — what to remove")
print("=" * 70)

for i, line in enumerate(lines):
    if '_drill = get_drill_for_skill' in line:
        block_indent = len(line) - len(line.lstrip())
        # Back up to find `if _PLAN_RUNNER_OK:`
        start = i
        for back in range(1, 6):
            if i - back >= 0 and 'if _PLAN_RUNNER_OK' in lines[i - back]:
                start = i - back
                break
        # Forward to find end
        end = min(i + 100, len(lines))
        for j in range(i + 1, min(i + 100, len(lines))):
            if not lines[j].strip():
                continue
            if (len(lines[j]) - len(lines[j].lstrip())) < block_indent:
                end = j
                break
        
        print(f"Lines {start+1} to {end} ({end-start} lines)")
        print(f"First line: {lines[start]!r}")
        print(f"Last line:  {lines[end-1]!r}")
        print()
        print("Sample of block:")
        for k in range(start, min(start + 8, end)):
            print(f"  {k+1}: {lines[k]}")
        if end - start > 8:
            print(f"  ... ({end - start - 8} more lines)")
            for k in range(max(start, end - 3), end):
                print(f"  {k+1}: {lines[k]}")
        break

# ===========================================
# DIAGNOSIS BLOCK (where to add dynamic focus)
# ===========================================
print()
print("=" * 70)
print("DIAGNOSIS BLOCK — where to add dynamic focus")
print("=" * 70)

for i, line in enumerate(lines):
    if "There is a mistake here" in line:
        insert_indent = len(line) - len(line.lstrip())
        print(f"'There is a mistake here' at line {i+1}")
        print(f"Indent: {insert_indent} spaces")
        print()
        print("Context (5 lines before to 15 lines after):")
        for k in range(max(0, i - 5), min(len(lines), i + 16)):
            marker = ">>>" if k == i else "   "
            print(f"{marker} {k+1:4d}: {lines[k]}")
        print()
        print(f"Diagnosis block ends when indentation drops below {insert_indent}")
        for j in range(i + 1, min(i + 30, len(lines))):
            curr = lines[j]
            if not curr.strip():
                continue
            curr_indent = len(curr) - len(curr.lstrip())
            if curr_indent < insert_indent:
                print(f"  End of diagnosis block: line {j+1} — {curr.strip()!r}")
                break
        break

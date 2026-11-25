"""Add undo + back to the main question input loop (collect_working)."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

if 'Type \'undo\' to fix last line' in src:
    print("FATAL: already patched")
    sys.exit(1)

# =========================================================
# PATCH 1 — Add undo + back commands after `low = stripped.lower()`
# =========================================================
old = '''        low = stripped.lower()

        # Question channel (? or /ask) - does NOT count as a working line'''

new = '''        low = stripped.lower()

        # Universal navigation: undo last line, or return to previous question
        if low in ("undo", "edit"):
            if steps:
                _removed = steps.pop()
                _removed_text = getattr(_removed, "raw_text", str(_removed))
                print(f"  [Removed line {len(steps)+1}: {_removed_text}]")
            else:
                print("  [Nothing to undo — you haven't written anything yet]")
            continue

        if low in ("b", "back", "prev"):
            print("  [Returning to previous question...]")
            return "PREV"

        # Question channel (? or /ask) - does NOT count as a working line'''

if old not in src:
    print("FATAL: main loop anchor not found")
    sys.exit(1)
src = src.replace(old, new, 1)
print("✓ Patch 1: undo + back added to collect_working")

# =========================================================
# PATCH 2 — Update the prompt so learners know these commands exist
# =========================================================
old_prompt = '''    print("Show your working. One line at a time.")
    print("  - Type 'done' when finished")
    print("  - Type 'answer: x = ...' for a single-answer attempt")
    print("  - Type any question ending in ? to ask Tanaka")
    print("  - Type 'q' to quit")
    print()'''

new_prompt = '''    print("Show your working. One line at a time.")
    print("  - Type 'done' when finished")
    print("  - Type 'answer: x = ...' for a single-answer attempt")
    print("  - Type any question ending in ? to ask Tanaka")
    print("  - Type 'v' for a variant, 'undo' to fix last line, 'back' to previous question")
    print("  - Type 'q' to quit")
    print()'''

if old_prompt not in src:
    print("WARN: prompt anchor not found — skipping prompt update")
else:
    src = src.replace(old_prompt, new_prompt, 1)
    print("✓ Patch 2: prompt updated with new commands")

cli.write_text(src, encoding="utf-8")
print("\nBoth patches written.")

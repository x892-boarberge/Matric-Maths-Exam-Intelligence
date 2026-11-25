"""Universal CLI Navigation: undo, back, and on-demand variants."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

# =========================================================
# FIX 1: Add `undo` and `back` to the main input loop
# =========================================================
# Find the main question input loop (usually around line 1150-1200)
old_loop = '''                        if _ln.lower() in ("q", "quit", "exit"):
                            # universal refinement: 3-option escape menu
                            print("\\n------------------------------------------------------------")
                            print("  What would you like to do?")
                            print("    1. Skip this question")
                            print("    2. Main menu")
                            print("    3. Quit entirely")
                            print("------------------------------------------------------------")
                            _choice = input("  > ").strip()
                            if _choice == "2":
                                return "MENU"
                            elif _choice == "3":
                                return "QUIT"
                            # choice 1 or invalid -> fall through to original skip
                        if _ln.lower() in ("q", "quit", "exit"):
                            return'''

new_loop = '''                        if _ln.lower() in ("q", "quit", "exit"):
                            # universal refinement: 3-option escape menu
                            print("\\n------------------------------------------------------------")
                            print("  What would you like to do?")
                            print("    1. Skip this question")
                            print("    2. Main menu")
                            print("    3. Quit entirely")
                            print("------------------------------------------------------------")
                            _choice = input("  > ").strip()
                            if _choice == "2":
                                return "MENU"
                            elif _choice == "3":
                                return "QUIT"
                            # choice 1 or invalid -> fall through to original skip
                        
                        if _ln.lower() in ("b", "back", "prev"):
                            return "PREV"
                            
                        if _ln.lower() in ("undo", "edit"):
                            if _var_lines:
                                _removed = _var_lines.pop()
                                print(f"  [Removed: {_removed}]")
                                print(f"  Line {len(_var_lines)+1}: ", end="", flush=True)
                                continue
                            else:
                                print("  [Nothing to undo]")
                                print(f"  Line 1: ", end="", flush=True)
                                continue

                        if _ln.lower() in ("q", "quit", "exit"):
                            return'''

if old_loop in src:
    src = src.replace(old_loop, new_loop, 1)
    print("✓ Fix 1: Added 'undo' and 'back' to main input loop")
else:
    print("WARN: Main input loop anchor not found. Checking alternate...")


# =========================================================
# FIX 2: Handle "PREV" in the subquestion loop
# =========================================================
old_dispatch = '''            if keep_going == "QUIT":
                break
            elif keep_going == "MENU":
                return "MENU"
            elif keep_going == "RETRY":
                _variant_practice_this_subq = True  # Persist across retries
                continue
            else:
                _i += 1  # Move to next subquestion
                _variant_practice_this_subq = False  # Reset for next subq'''

new_dispatch = '''            if keep_going == "QUIT":
                break
            elif keep_going == "MENU":
                return "MENU"
            elif keep_going == "RETRY":
                _variant_practice_this_subq = True  # Persist across retries
                continue
            elif keep_going == "PREV":
                if _i > 0:
                    _i -= 1  # Move back one subquestion
                    _variant_practice_this_subq = False
                    print("\\n  [Returning to previous question...]\\n")
                    continue
                else:
                    print("\\n  [Already at the first question of this block]\\n")
                    continue
            else:
                _i += 1  # Move to next subquestion
                _variant_practice_this_subq = False  # Reset for next subq'''

if old_dispatch in src:
    src = src.replace(old_dispatch, new_dispatch, 1)
    print("✓ Fix 2: Handled 'PREV' to go back a question")
else:
    print("WARN: Dispatch anchor not found.")

# =========================================================
# FIX 3: Add undo/back to the VARIANT loop as well
# =========================================================
old_var_loop = '''                        if _ln.lower() == "done":
                            break'''
new_var_loop = '''                        if _ln.lower() == "done":
                            break
                        if _ln.lower() in ("b", "back", "skip"):
                            print("  [Skipping variant...]")
                            break
                        if _ln.lower() in ("undo", "edit"):
                            if _var_lines:
                                _removed = _var_lines.pop()
                                print(f"  [Removed: {_removed}]")
                                print(f"  Line {len(_var_lines)+1}: ", end="", flush=True)
                                continue
                            else:
                                print("  [Nothing to undo]")
                                print(f"  Line 1: ", end="", flush=True)
                                continue'''

if old_var_loop in src:
    src = src.replace(old_var_loop, new_var_loop, 1)
    print("✓ Fix 3: Added 'undo' and 'skip' to variant loop")
else:
    print("WARN: Variant loop anchor not found.")

cli.write_text(src, encoding="utf-8")

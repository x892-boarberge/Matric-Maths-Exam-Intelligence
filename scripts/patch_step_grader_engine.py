"""Fix step_grader.py: universal math normalization and forgiving token matching."""
import sys, datetime
from pathlib import Path

sg = Path("src/tutor/step_grader.py")
backup = sg.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(sg.read_bytes())
print(f"Backup: {backup}")

src = sg.read_text(encoding="utf-8")

# 1. Update _norm to strip prefixes like CV:, Answer:, and implicit multiplication
old_norm = '''def _norm(s: str) -> str:
    s = s.lower().strip()
    s = s.replace("\\u00d7", "*").replace("\\u2212", "-").replace("\\u2013", "-")
    s = s.replace("\\u2234", " ").replace("\\u2235", " ")
    s = re.sub(r"^\\s*(therefore|so|hence|thus)\\b\\s*", "", s)
    s = re.sub(r"^=+\\s*", "", s)  # strip leading '=' (continuation lines)
    s = s.replace("!=", "\\u2260")  # != to 鈮?
    s = re.sub(r"(\\d),(\\d)", r"\\1.\\2", s)
    return s'''

new_norm = '''def _norm(s: str) -> str:
    s = s.lower().strip()
    s = s.replace("\\u00d7", "*").replace("\\u2212", "-").replace("\\u2013", "-")
    s = s.replace("\\u2234", " ").replace("\\u2235", " ")
    # Strip prefixes: therefore, so, hence, thus, CV:, Answer:
    s = re.sub(r"^\\s*(therefore|so|hence|thus)\\b\\s*", "", s)
    s = re.sub(r"^\\s*(cv|critical values?|answer|sol|solution)\\s*[:：]\\s*", "", s)
    s = re.sub(r"^=+\\s*", "", s)  # strip leading '=' (continuation lines)
    s = s.replace("!=", "\\u2260")
    s = re.sub(r"(\\d),(\\d)", r"\\1.\\2", s)
    # Strip implicit multiplication * to help match 4(2^x) vs 4*(2^x)
    s = s.replace("*", "")
    return s'''

if old_norm in src:
    src = src.replace(old_norm, new_norm, 1)
    print("✓ Fix 1: _norm updated (strips CV:, answer:, *, etc.)")
else:
    print("WARN: _norm anchor not found. Checking alternate...")

# 2. Make _line_matches more forgiving (subset matching for all steps, not just final)
old_match = '''        if is_final:
            if set(ft).issubset(lt_set):
                return True
        else:
            if ft == lt:
                return True
    return False'''

new_match = '''        # Universal fix: if the expected tokens are a subset of the learner's tokens, it's a match.
        # This handles learners adding "=0" or intermediate steps.
        if set(ft).issubset(lt_set):
            return True
        # Fallback: exact match
        if ft == lt:
            return True
    return False'''

if old_match in src:
    src = src.replace(old_match, new_match, 1)
    print("✓ Fix 2: _line_matches updated (subset matching for all steps)")
else:
    print("WARN: _line_matches anchor not found.")

sg.write_text(src, encoding="utf-8")

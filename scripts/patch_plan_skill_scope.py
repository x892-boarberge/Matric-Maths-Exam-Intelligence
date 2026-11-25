"""Scope plan actions by current skill — universal fix, all papers all years."""
import sys, datetime
from pathlib import Path

# =========================================================
# FIX 1: plan_runner — accept and filter by current_skill_id
# =========================================================
pr = Path("src/tutor/plan_runner.py")
backup = pr.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(pr.read_bytes())
print(f"Backup: {backup}")

src = pr.read_text(encoding="utf-8")

old_fn = '''def get_all_active_actions(learner_id):
    """Return all actions from the latest plan."""
    plan = load_latest_plan(learner_id)
    if not plan:
        return []
    return plan.get("priority_actions", [])'''

new_fn = '''def get_all_active_actions(learner_id, current_skill_id=None):
    """Return actions from the latest plan, filtered by current skill.
    
    If current_skill_id is provided, only actions matching that skill
    (or unscoped actions with no skill_id) are returned. This prevents
    the "Tutor focus" for one skill from leaking onto unrelated questions.
    """
    plan = load_latest_plan(learner_id)
    if not plan:
        return []
    actions = plan.get("priority_actions", [])
    if current_skill_id:
        filtered = [
            a for a in actions
            if a.get("skill_id") == current_skill_id
            or not a.get("skill_id")  # unscoped = always show
        ]
        return filtered
    return actions'''

if old_fn not in src:
    print("FATAL: get_all_active_actions anchor not found")
    sys.exit(1)

src = src.replace(old_fn, new_fn, 1)
pr.write_text(src, encoding="utf-8")
print("Fix 1 applied: get_all_active_actions filters by skill_id")


# =========================================================
# FIX 2: CLI — pass problem.skill_id when calling
# =========================================================
cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

# Find all calls to get_all_active_actions
import re
call_pattern = re.compile(r'get_all_active_actions\(([^)]+)\)')
matches = call_pattern.findall(src)
print(f"Found {len(matches)} calls to get_all_active_actions:")
for m in matches:
    print(f"  ({m})")

# Patch each call to pass current_skill_id
# Common patterns: get_all_active_actions(learner_id) or get_all_active_actions(_lid)
fixed_count = 0
for arg in set(matches):
    if "current_skill_id" in arg:
        continue  # already patched
    old_call = f"get_all_active_actions({arg})"
    # Add skill_id if we can find problem in scope — usually `problem` or `p`
    # Safe pattern: use getattr to avoid crash if not present
    new_call = f"get_all_active_actions({arg}, current_skill_id=getattr(problem, 'skill_id', None))"
    if old_call in src:
        src = src.replace(old_call, new_call, 1)
        fixed_count += 1
        print(f"  Patched: {old_call}")
        print(f"       -> {new_call}")

if fixed_count == 0:
    print("WARN: no calls patched. Check the call sites manually:")
    # Show context for debugging
    for line_num, line in enumerate(src.split("\n"), 1):
        if "get_all_active_actions" in line:
            print(f"  Line {line_num}: {line.strip()}")

cli.write_text(src, encoding="utf-8")
print(f"\nFix 2 applied: {fixed_count} CLI call(s) updated")


# =========================================================
# FIX 3: Mark old plan as stale (age-based — but non-destructive)
# =========================================================
# Just verify plan age
import json
plan_dir = Path("data/plans")
if plan_dir.exists():
    plans = sorted(plan_dir.glob("thabo_plan_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if plans:
        latest = plans[0]
        from datetime import datetime as _dt
        age_days = (_dt.now() - _dt.fromtimestamp(latest.stat().st_mtime)).days
        print(f"\nThabo's latest plan: {latest.name} (age: {age_days} days)")
        if age_days > 7:
            print(f"  ⚠️  Plan is {age_days} days old. Consider regeneration.")
            print(f"  (Part 9 item: wire plan regeneration to session end)")

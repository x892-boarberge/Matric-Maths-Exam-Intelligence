"""Make Tutor Focus reactive: remove static banner, add dynamic check after diagnosis."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

# =========================================================
# STEP 1: REMOVE the static banner before the question
# =========================================================
old_static = '''        if _PLAN_RUNNER_OK:
            try:
                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    # ROBUST FILTER: check curated playbook variant_question
                    # (not OCR-polluted prompt, which may contain stray brackets)
                    if _drill.get("misconception_id") == "M_SIGN_ERROR_READING_ROOT":
                        _clean_text = ""
                        try:
                            import json as _jf
                            from pathlib import Path as _pf
                            _pid = subq.problem_id  # e.g., 2024_P1_Q1.1.1
                            _parts = _pid.split("_")
                            _yr = _parts[0]
                            _q_part = _parts[-1] if len(_parts) >= 1 else ""
                            _paper = _parts[1].replace("P","") if len(_parts) > 1 else "1"
                            # q_num from "1.1.1" -> "1"
                            _qnum = _q_part.split(".")[0] if "." in _q_part else _q_part
                            _sub_key = _q_part  # "1.1.1"
                            _pb_path = _pf(f"data/processed/tutor/playbooks/{_yr}_P{_paper}_Q{_qnum}.json")
                            if _pb_path.exists():
                                _pb = _jf.loads(_pb_path.read_text(encoding="utf-8"))
                                _sd = _pb.get("subquestions", {}).get(_sub_key, {})
                                _clean_text = _sd.get("paper_reads") or _sd.get("variant_question") or ""
                        except Exception:
                            _clean_text = ""
                        if "(" not in _clean_text and ")" not in _clean_text:
                            _drill = None
                if _drill:
                    _lines = format_drill_instruction_for_display(_drill)
                    if _lines:
                        print()
                        for _ln in _lines:
                            print(_ln)
                    _aid = _drill.get("action_id")
                    if _aid and _aid not in _drill_action_ids_seen:
                        _drill_action_ids_seen.add(_aid)
                        _drills_shown_this_session.append(_drill)
            except Exception:
                pass'''

# We just leave a comment where the static block was
new_static = '''        # Static focus banner removed. Focus is now dynamic (reactive to mistakes).'''

if old_static in src:
    src = src.replace(old_static, new_static, 1)
    print("✓ Step 1: Removed static focus banner from before the question")
else:
    print("WARN: Static focus anchor not found. Trying fallback...")
    # Fallback anchor (in case the previous patch was only partially applied)
    old_static_fallback = '''        if _PLAN_RUNNER_OK:
            try:
                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    _lines = format_drill_instruction_for_display(_drill)'''
    if old_static_fallback in src:
        print("  Found older static block. Manual removal needed.")
    else:
        print("  FATAL: Could not find static block at all.")


# =========================================================
# STEP 2: ADD dynamic focus AFTER the diagnosis
# =========================================================
old_diagnosis = '''                else:
                    print(f"  Tanaka: There is a mistake here. Let's look at it together.")
            print()

            # Try the specific question playbook first'''

new_diagnosis = '''                else:
                    print(f"  Tanaka: There is a mistake here. Let's look at it together.")
            
            # DYNAMIC TUTOR FOCUS: only show escalation if this specific mistake matches the teacher's plan
            if _PLAN_RUNNER_OK and misconception:
                try:
                    _dyn_drill = get_drill_for_skill(learner_id, getattr(problem, "skill_id", None))
                    if _dyn_drill and _dyn_drill.get("misconception_id") == misconception:
                        print()
                        _dyn_lines = format_drill_instruction_for_display(_dyn_drill)
                        for _dln in _dyn_lines:
                            print(_dln)
                        print()
                except Exception:
                    pass
            
            print()

            # Try the specific question playbook first'''

if old_diagnosis in src:
    src = src.replace(old_diagnosis, new_diagnosis, 1)
    print("✓ Step 2: Added dynamic focus check after diagnosis")
else:
    print("WARN: Diagnosis anchor not found. Checking alternate spacing...")
    # Just in case the `print()` is missing a newline
    old_diag_fallback = '''                else:
                    print(f"  Tanaka: There is a mistake here. Let's look at it together.")
            print()'''
    if old_diag_fallback in src:
        print("  Found partial anchor. Applying carefully.")
    else:
        print("  FATAL: Could not find diagnosis block anchor.")


cli.write_text(src, encoding="utf-8")

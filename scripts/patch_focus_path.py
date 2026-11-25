"""Fix focus filter path parsing (double Q bug)."""
import sys, datetime
from pathlib import Path

cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

old_block = '''                            _pid = subq.problem_id
                            _parts = _pid.split("_")
                            _yr = _parts[0]
                            _q_part = _parts[-1] if len(_parts) >= 1 else ""
                            _paper = _parts[1].replace("P","") if len(_parts) > 1 else "1"
                            _qnum = _q_part.split(".")[0] if "." in _q_part else _q_part
                            _sub_key = _q_part
                            _pb_path = _pf(f"data/processed/tutor/playbooks/{_yr}_P{_paper}_Q{_qnum}.json")'''

new_block = '''                            _pid = subq.problem_id
                            # Example: 2024_P1_Q1.1.1
                            _parts = _pid.split("_")
                            _yr = _parts[0]  # "2024"
                            _paper = _parts[1].replace("P", "")  # "1"
                            _sub_key = _parts[-1].lstrip("Q")  # "1.1.1"
                            _qnum = _sub_key.split(".")[0]  # "1"
                            _pb_path = _pf(f"data/processed/tutor/playbooks/{_yr}_P{_paper}_Q{_qnum}.json")'''

if old_block in src:
    src = src.replace(old_block, new_block, 1)
    cli.write_text(src, encoding="utf-8")
    print("✓ Fix applied: Playbook path parsing corrected")
else:
    print("FATAL: Anchor not found.")

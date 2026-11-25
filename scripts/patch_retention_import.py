"""Fix retention check crash: missing 'Path' import."""
import sys, datetime
from pathlib import Path

# =========================================================
# FIX 1: Ensure 'from pathlib import Path' is in cli_tutor.py
# =========================================================
cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

if "from pathlib import Path" not in src and "import pathlib" not in src:
    # Insert at the very top, after docstring if present
    lines = src.split("\n")
    insert_idx = 0
    for i, line in enumerate(lines):
        if line.startswith('"""') or line.startswith("'''"):
            # Skip docstring
            pass
        elif line.startswith("import ") or line.startswith("from "):
            insert_idx = i
            break
    lines.insert(insert_idx, "from pathlib import Path")
    src = "\n".join(lines)
    cli.write_text(src, encoding="utf-8")
    print("✓ Fix 1: Added 'from pathlib import Path' to cli_tutor.py")
else:
    print("SKIP: Path already imported in cli_tutor.py")

# =========================================================
# FIX 2: Ensure 'from pathlib import Path' is in retention_scheduler.py
# =========================================================
rs = Path("src/tutor/retention_scheduler.py")
if rs.exists():
    rs_backup = rs.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
    rs_backup.write_bytes(rs.read_bytes())
    
    rs_src = rs.read_text(encoding="utf-8")
    if "from pathlib import Path" not in rs_src and "import pathlib" not in rs_src:
        rs_lines = rs_src.split("\n")
        rs_insert_idx = 0
        for i, line in enumerate(rs_lines):
            if line.startswith("import ") or line.startswith("from "):
                rs_insert_idx = i
                break
        rs_lines.insert(rs_insert_idx, "from pathlib import Path")
        rs.write_text("\n".join(rs_lines), encoding="utf-8")
        print("✓ Fix 2: Added 'from pathlib import Path' to retention_scheduler.py")
    else:
        print("SKIP: Path already imported in retention_scheduler.py")
else:
    print("WARN: retention_scheduler.py not found.")

# =========================================================
# FIX 3: Check if any OTHER files using Path lack the import
# =========================================================
print("\nChecking other src/tutor files for missing Path imports...")
for py_file in Path("src/tutor").glob("*.py"):
    content = py_file.read_text(encoding="utf-8")
    if "Path(" in content and "from pathlib import Path" not in content and "import pathlib" not in content:
        print(f"  ⚠️ {py_file.name} uses Path but doesn't import it.")

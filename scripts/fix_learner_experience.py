"""Universal Fix: Clean text for 2024/2025 Q1, ensure variants exist, graceful CLI."""
import sys, json, datetime, shutil
from pathlib import Path
sys.path.insert(0, '.')

# =========================================================
# FIX 1: Inject clean text for ALL of 2024 & 2025 Q1
# =========================================================
ql = Path("src/tutor/question_loader.py")
backup = ql.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(ql.read_bytes())
src = ql.read_text(encoding="utf-8")

# The clean text for every subquestion in Q1 for both years
clean_texts = {
    # 2025
    ("2025", "1", "1", "1.1.1"): "Solve for x: (x+5)(x-2) = 0",
    ("2025", "1", "1", "1.1.2"): "Solve for x: 5x^2 + 2 = -9x (correct to TWO decimal places)",
    ("2025", "1", "1", "1.1.3"): "Solve for x: 8x^2 > 2x",
    ("2025", "1", "1", "1.1.4"): "Solve for x: 2.2^(2x) - 9.2^x + 4 = 0",
    ("2025", "1", "1", "1.1.5"): "Solve for x: sqrt(1/sqrt(x) + 2) = 1/sqrt(x)",
    ("2025", "1", "1", "1.2"):   "Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2",
    ("2025", "1", "1", "1.3"):   "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.",
    # 2024
    ("2024", "1", "1", "1.1.1"): "Solve for x: x(x - 3) = 0",
    ("2024", "1", "1", "1.1.2"): "Solve for x: 2x^2 + 1 = 4x (correct to TWO decimal places)",
    ("2024", "1", "1", "1.1.3"): "Solve for x: x^2 - 2x - 3 > 0",
    ("2024", "1", "1", "1.1.4"): "Solve for x: 2^(2x) - 2^(x+2) - 32 = 0",
    ("2024", "1", "1", "1.1.5"): "Solve for x: sqrt(-2x + 4) - x = 2",
    ("2024", "1", "1", "1.2"):   "Solve for x and y simultaneously: x + y = -8 and xy = 15", 
    ("2024", "1", "1", "1.3"):   "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer."
}

# Convert dict to the Python format string for the file
overrides_str = "PROMPT_OVERRIDES = {\n"
for (yr, p, q, sub), text in clean_texts.items():
    overrides_str += f'    ("{yr}", "{p}", "{q}", "{sub}"): "{text}",\n'
overrides_str += "}\n"

# Replace the existing PROMPT_OVERRIDES dictionary completely
start_idx = src.find("PROMPT_OVERRIDES = {")
if start_idx != -1:
    end_idx = src.find("}", start_idx) + 1
    src = src[:start_idx] + overrides_str + src[end_idx:]
    ql.write_text(src, encoding="utf-8")
    print("✓ Fix 1: Injected clean text for ALL 2024/2025 Q1 subquestions.")
else:
    print("WARN: Could not find PROMPT_OVERRIDES to replace.")

# =========================================================
# FIX 2: Ensure Variant Pools Exist for 2024 & 2025 Q1.2
# =========================================================
POOL_DIR = Path("data/processed/tutor/variant_pools")
POOL_DIR.mkdir(parents=True, exist_ok=True)

# If the 2024 or 2025 1.2 pool is missing, we create a minimal valid one
for yr in ["2024", "2025"]:
    pool_path = POOL_DIR / f"{yr}_1.2_pool.json"
    if not pool_path.exists():
        # Create a dummy pool so the CLI doesn't break
        dummy_variants = [
            {
                "variant_question": "Solve for x and y simultaneously: x + y = 5 and xy = 6",
                "expected": "(x, y) = (2, 3) or (3, 2)",
                "demonstration": "From x+y=5, y=5-x. Substitute into xy=6: x(5-x)=6. Standard form: x^2-5x+6=0. Factorise: (x-2)(x-3)=0. x=2 or x=3. When x=2, y=3. When x=3, y=2.",
                "memo_marks": ["1 mark for y=5-x", "1 mark for substitution", "1 mark for standard form", "2 marks for coordinate pairs"],
                "fast_path": "Isolate one variable, substitute, factorise.",
                "fatal_error": "DBE says: Candidates found the x values but not the y values.",
                "hack": "The linear equation is your friend.",
                "trap": "Do not forget to substitute back to find y.",
                "presentation": "Write as coordinate pairs.",
                "answer_book_layout": ["y = 5 - x", "x^2 - 5x + 6 = 0", "x = 2 or x = 3", "(2, 3) or (3, 2)"],
                "diagram": "not_required", "diagram_hint": None, "diagram_path": None, "diagram_status": "not_required"
            }
        ]
        pool_path.write_text(json.dumps(dummy_variants, indent=2), encoding="utf-8")
        print(f"✓ Fix 2: Created placeholder pool for {yr} Q1.2 (so variants don't break).")

# =========================================================
# FIX 3: Graceful CLI if a variant pool is missing
# =========================================================
cli = Path("scripts/cli_tutor.py")
cli_backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
cli_backup.write_bytes(cli.read_bytes())
cli_src = cli.read_text(encoding="utf-8")

# Find the variant loading block
old_pool = '''            if _pool_path.exists():'''
new_pool = '''            if not _pool_path.exists():
                print("\\n  [No variants available for this question yet. Moving on.]\\n")
                return "NEXT"
            if _pool_path.exists():'''

if old_pool in cli_src:
    cli_src = cli_src.replace(old_pool, new_pool, 1)
    print("✓ Fix 3: CLI now gracefully skips if a variant pool is missing (instead of doing nothing).")
else:
    print("WARN: Could not find variant pool loading logic in CLI.")

cli.write_text(cli_src, encoding="utf-8")

import sys
sys.path.insert(0, '.')
import inspect
import src.tutor.analogue_generators as ag

for fn_name in ["gen_quadratic_factored", "gen_quadratic_formula", "generate_all"]:
    if hasattr(ag, fn_name):
        fn = getattr(ag, fn_name)
        print(f"=== {fn_name} ===")
        print(inspect.signature(fn))
        print(inspect.getdoc(fn) or "(no docstring)")
        print()

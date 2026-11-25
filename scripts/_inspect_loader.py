import sys
sys.path.insert(0, '.')
import src.tutor.question_loader as ql
import inspect

print("=== Public functions in question_loader ===")
for name in dir(ql):
    if not name.startswith('_'):
        obj = getattr(ql, name)
        if callable(obj):
            try:
                sig = str(inspect.signature(obj))
            except (ValueError, TypeError):
                sig = "(?)"
            print(f"  {name}{sig}")
        elif not inspect.ismodule(obj):
            print(f"  {name} = {repr(obj)[:80]}")

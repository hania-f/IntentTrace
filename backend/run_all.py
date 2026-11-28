"""Tiny runner for machines without pytest:  python tests/run_all.py"""
import importlib
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main(modules=("test_demos", "test_robustness", "test_llm", "test_api")):
    failed = total = 0
    for name in modules:
        try:
            mod = importlib.import_module(name)
        except ImportError as e:
            print("SKIP %s (%s)" % (name, e))
            continue
        for fn_name in sorted(n for n in dir(mod) if n.startswith("test_")):
            total += 1
            try:
                getattr(mod, fn_name)()
                print("PASS %s.%s" % (name, fn_name))
            except Exception:
                failed += 1
                print("FAIL %s.%s" % (name, fn_name))
                traceback.print_exc()
    print("\n%d passed, %d failed" % (total - failed, failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

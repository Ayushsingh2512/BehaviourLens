"""Run real statistical regression functions against isolated in-memory mutants."""

import importlib
import json
import runpy
import sys
import types
from pathlib import Path

MUTANTS = (
    (
        "reliability",
        "MIN_BLOCKS = 8",
        "MIN_BLOCKS = 7",
        "test_runtime_welch_reference_with_imbalance_and_zero_variance",
    ),
    (
        "validate",
        "int(not positive and alarm is not None),",
        "int(alarm is not None and (not positive or alarm < 3)),",
        "test_early_positive_alarm_not_in_negative_episode_denominator",
    ),
)


def main():
    root = Path(__file__).resolve().parents[1]
    tests = root / "test_audit_statistics.py"
    results = []
    for name, old, new, selector in MUTANTS:
        unmodified = importlib.import_module(name)
        source = Path(unmodified.__file__).read_text(encoding="utf-8")
        assert source.count(old) == 1
        runpy.run_path(str(tests))[selector]()
        mutant = types.ModuleType(name)
        mutant.__file__ = unmodified.__file__
        sys.modules[name] = mutant
        try:
            exec(
                compile(source.replace(old, new), mutant.__file__, "exec"),
                mutant.__dict__,
            )
            try:
                runpy.run_path(str(tests))[selector]()
            except AssertionError as exc:
                results.append(
                    {
                        "module": name,
                        "test": selector,
                        "reference_passed": True,
                        "mutant_killed": True,
                        "observed": str(exc),
                    }
                )
            else:
                results.append(
                    {
                        "module": name,
                        "test": selector,
                        "reference_passed": True,
                        "mutant_killed": False,
                    }
                )
        finally:
            sys.modules[name] = unmodified
    print(json.dumps(results, indent=2))
    if not all(result["mutant_killed"] for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

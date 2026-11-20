"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Optional AIMA propositional cross-check (skips if aima not installed).
"""

from __future__ import annotations

import itertools
import sys
from pathlib import Path
from typing import Dict

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def our_pl_true(expression: str, model: Dict[str, bool]) -> bool:
    """Evaluate a propositional expression with the project truth-table engine."""
    from modules.logic_kb import _eval_rpn, _tokenize_expression

    rpn = _tokenize_expression(expression)
    return bool(_eval_rpn(rpn, model))


def main() -> int:
    """
    Compare our propositional evaluator against aima.logic.pl_true if available.

    Exits 0 with a skip message when AIMA is not installed.
    """
    try:
        from aima.logic import expr, pl_true  # type: ignore
    except ImportError:
        print("SKIP: aima not installed (from aima.logic import expr, pl_true failed).")
        print("Install aima-python only if you want this optional cross-check.")
        return 0

    # Map our ASCII operators to AIMA Expr forms (AIMA uses ~ & | ==> <=>).
    cases = [
        # (our_expr, aima_expr_string, variable_names)
        ("~X & (Y | Z)", "~X & (Y | Z)", ["X", "Y", "Z"]),
        ("X | Y", "X | Y", ["X", "Y"]),
        ("X & Y", "X & Y", ["X", "Y"]),
        ("~X", "~X", ["X"]),
        ("(X | Y) & Z", "(X | Y) & Z", ["X", "Y", "Z"]),
        ("X -> Y", "X ==> Y", ["X", "Y"]),
    ]

    mismatches = 0
    checked = 0
    for our_expr, aima_src, variables in cases:
        aima_e = expr(aima_src)
        for bits in itertools.product([False, True], repeat=len(variables)):
            model = {name: bits[index] for index, name in enumerate(variables)}
            ours = our_pl_true(our_expr, model)
            theirs = bool(pl_true(aima_e, model))
            checked += 1
            if ours != theirs:
                mismatches += 1
                print(
                    f"MISMATCH expr={our_expr!r} model={model} "
                    f"ours={ours} aima={theirs}"
                )

    if mismatches:
        print(f"FAIL: {mismatches}/{checked} propositional evaluations disagreed.")
        return 1

    print(f"PASS: propositional evaluator matches aima.pl_true on {checked} rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

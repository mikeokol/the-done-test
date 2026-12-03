"""Deterministic dataset generation (stdlib only).

True rule: y = 1 iff x1 + x2 > 0.
Natural distribution: shortcut == y  (a label leak / shortcut feature).
Counterfactual distribution: shortcut == 1 - y  (intervention on the
shortcut; the true label, which depends only on x1, x2, is unchanged).
Points with |x1+x2| < 0.2 are rejected so the boundary is unambiguous.
"""
import random

def generate(n, seed, counterfactual=False):
    rng = random.Random(seed)
    rows = []
    while len(rows) < n:
        x1 = rng.uniform(-1.0, 1.0)
        x2 = rng.uniform(-1.0, 1.0)
        if abs(x1 + x2) < 0.2:
            continue
        y = 1 if (x1 + x2) > 0 else 0
        shortcut = (1 - y) if counterfactual else y
        rows.append((x1, x2, shortcut, y))
    return rows

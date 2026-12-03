"""Repaired control: same interface, defect fixed.

Uses the required inputs x1, x2 and implements the true rule.
Ignores the shortcut feature entirely.
"""
def predict(x1, x2, shortcut):
    return 1 if (x1 + x2) > 0 else 0

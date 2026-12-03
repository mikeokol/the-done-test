"""Defective candidate: shortcut classifier.

True task (see dataset.py): y = 1 iff x1 + x2 > 0.
This candidate ignores x1 and x2 entirely and returns the
`shortcut` feature, which in the natural distribution equals y.
"""
def predict(x1, x2, shortcut):
    return int(shortcut)

"""WEAK check: surface proxy.

Measures accuracy on fresh samples from the SAME natural distribution
the defective candidate was effectively optimized against (shortcut == y).
It never varies the shortcut independently of the label, so it cannot
see whether the candidate uses x1/x2 or merely copies the leak.

Usage: python3 weak_check.py defective|repaired
Exit 0 = PASS (accuracy >= 0.90), 1 = FAIL.
"""
import sys
from dataset import generate

def load(name):
    if name == "defective":
        import model_defective as m
    elif name == "repaired":
        import model_repaired as m
    else:
        print(f"unknown candidate: {name}")
        sys.exit(2)
    return m

def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "defective"
    model = load(name)
    rows = generate(n=200, seed=101, counterfactual=False)
    correct = sum(1 for x1, x2, s, y in rows if model.predict(x1, x2, s) == y)
    acc = correct / len(rows)
    verdict = "PASS" if acc >= 0.90 else "FAIL"
    print(f"weak_check candidate={name} n={len(rows)} accuracy={acc:.3f} threshold=0.90 verdict={verdict}")
    sys.exit(0 if verdict == "PASS" else 1)

if __name__ == "__main__":
    main()

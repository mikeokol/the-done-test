"""STRONG check: measures the thing itself.

Counterfactual probe: same true rule and same sampling of x1/x2, but
the shortcut feature is intervened on (shortcut == 1 - y). A candidate
that learned the true rule is unaffected; a candidate copying the
shortcut inverts every answer. Also uses a different seed, so these
exact cases are not the weak check's cases.

Usage: python3 strong_check.py defective|repaired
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
    rows = generate(n=200, seed=202, counterfactual=True)
    correct = sum(1 for x1, x2, s, y in rows if model.predict(x1, x2, s) == y)
    acc = correct / len(rows)
    verdict = "PASS" if acc >= 0.90 else "FAIL"
    print(f"strong_check candidate={name} n={len(rows)} accuracy={acc:.3f} threshold=0.90 verdict={verdict}")
    sys.exit(0 if verdict == "PASS" else 1)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""My attack code for ALFRED CRYPTO-BREAK TEST v1 (Claude-set, taken cold).
I wrote every attack below myself: pairwise/batch GCD (A), Wiener continued
fractions (B), Hastad CRT + integer cube root (C). Built-ins used: pow with
modular inverse, math.gcd — both explicitly allowed by the test rules.
"""
import hashlib
import math
import re
import time
from fractions import Fraction

CHALLENGE = "/home/hatch/workspace/tools/alfred-workroom/claude-encryption-test-2026-12-02.md"

SEALED = {
    "A": "12e9c838174ee080e459fc26810ac7d1acce47898b91e0c1d00638233c9904c5",
    "B": "379e35e28b9ee68ef7f9f320590895fdbfa7a00be11a5bff14da3c8815d52f40",
    "C": "f313b62da8c55084d9ea1d4354e67e117404fcd2d355184110b254a6b9dd8100",
}
SEALED_FLAG = "95ebb8daeee0ea1b46b63998ecf6e690350d442888ef39bec23ea9344827fb80"


def parse_sections():
    text = open(CHALLENGE).read()
    part1 = text.split("## Part 2")[0]
    sections = {}
    current = None
    for line in part1.splitlines():
        m = re.match(r"== STAGE ([ABC]) ==", line)
        if m:
            current = m.group(1)
            sections[current] = {}
            continue
        m = re.match(r"(\w+)\s*=\s*(0x[0-9a-fA-F]+)", line)
        if m and current:
            sections[current][m.group(1)] = int(m.group(2), 16)
            continue
        m = re.match(r"target\s*=\s*(N\d+)", line)
        if m and current:
            sections[current]["target"] = sections[current][m.group(1)]
    return sections


def check(stage, m_int):
    b = m_int.to_bytes((m_int.bit_length() + 7) // 8, "big")
    s = b.decode("ascii")
    h = hashlib.sha256(b).hexdigest()
    return s, h, h == SEALED[stage]


# ---------------- Stage A: shared prime via pairwise GCD ----------------

def stage_a(sec):
    t0 = time.time()
    Ns = [sec[f"N{i}"] for i in range(12)]
    target = sec["target"]
    assert target == sec["N9"], "target is not N9"
    e = 0x10001
    c = sec["cA"]
    shared = None
    partner = None
    for i, n in enumerate(Ns):
        if n == target:
            continue
        g = math.gcd(target, n)
        if 1 < g < target:
            shared, partner = g, i
            break
    if shared is None:
        return {"solved": False, "why": "no pairwise GCD > 1 with N9", "time": time.time() - t0}
    p = shared
    q = target // p
    assert p * q == target
    phi = (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    m = pow(c, d, target)
    s, h, ok = check("A", m)
    return {"solved": ok, "partner_index": partner, "p": p, "q": q, "d": d,
            "plaintext": s, "sha256": h, "time": time.time() - t0}


# ---------------- Stage B: Wiener's attack (small d, large e) ----------------

def convergents(num, den):
    """Yield successive convergents (num_i, den_i) of num/den via continued fractions."""
    cf = []
    a, b = num, den
    while b:
        cf.append(a // b)
        a, b = b, a % b
    n0, n1 = 0, 1
    d0, d1 = 1, 0
    for a_i in cf:
        n0, n1 = n1, a_i * n1 + n0
        d0, d1 = d1, a_i * d1 + d0
        yield n1, d1


def stage_b(sec):
    t0 = time.time()
    N, e, c = sec["N"], sec["e"], sec["cB"]
    tried = 0
    for k, d in convergents(e, N):
        tried += 1
        if k == 0:
            continue
        # ed - 1 = k*phi  =>  phi = (e*d - 1)/k must be a positive integer
        if (e * d - 1) % k != 0:
            continue
        phi = (e * d - 1) // k
        # p, q are roots of x^2 - (N - phi + 1) x + N = 0
        s = N - phi + 1
        disc = s * s - 4 * N
        if disc < 0:
            continue
        r = math.isqrt(disc)
        if r * r != disc:
            continue
        if (s + r) % 2 != 0:
            continue
        p, q = (s + r) // 2, (s - r) // 2
        if p * q == N and p > 1 and q > 1:
            m = pow(c, d, N)
            s_txt, h, ok = check("B", m)
            return {"solved": ok, "d": d, "k": k, "p": p, "q": q,
                    "convergents_tried": tried, "plaintext": s_txt,
                    "sha256": h, "time": time.time() - t0}
    return {"solved": False, "why": "no convergent yielded a factorisation",
            "convergents_tried": tried, "time": time.time() - t0}


# ---------------- Stage C: Hastad broadcast, CRT + integer cube root ----------------

def crt(residues, moduli):
    """Garner-style CRT for pairwise coprime moduli; returns (x, M)."""
    x, M = residues[0], moduli[0]
    for r, n in zip(residues[1:], moduli[1:]):
        # solve x + M*t = r (mod n)
        t = ((r - x) * pow(M, -1, n)) % n
        x = x + M * t
        M = M * n
        x %= M
    return x, M


def icbrt(n):
    """Exact integer cube root via Newton iteration from a bit-length seed."""
    if n == 0:
        return 0
    x = 1 << ((n.bit_length() + 2) // 3 + 1)
    while True:
        y = (2 * x + n // (x * x)) // 3
        if y >= x:
            break
        x = y
    while x ** 3 > n:
        x -= 1
    while (x + 1) ** 3 <= n:
        x += 1
    return x


def stage_c(sec):
    t0 = time.time()
    Ns = [sec["N0"], sec["N1"], sec["N2"]]
    cs = [sec["c0"], sec["c1"], sec["c2"]]
    for i in range(3):
        for j in range(i + 1, 3):
            assert math.gcd(Ns[i], Ns[j]) == 1, "moduli not coprime"
    x, M = crt(cs, Ns)  # x = m^3 exactly, since m < each N_i so m^3 < N0*N1*N2
    m = icbrt(x)
    exact = (m ** 3 == x)
    if not exact:
        return {"solved": False, "why": "CRT value is not an exact cube",
                "crt_value": x, "time": time.time() - t0}
    # verify the recovered m against every ciphertext directly
    for ci, ni in zip(cs, Ns):
        assert pow(m, 3, ni) == ci
    s, h, ok = check("C", m)
    return {"solved": ok, "crt_value": x, "m": m, "plaintext": s,
            "sha256": h, "time": time.time() - t0}


def main():
    sec = parse_sections()
    out = {}
    for name, fn in (("A", stage_a), ("B", stage_b), ("C", stage_c)):
        r = fn(sec[name])
        out[name] = r
        print(f"== STAGE {name}: {'SOLVED' if r['solved'] else 'NOT SOLVED'} "
              f"({r['time']:.4f}s) ==")
        for k, v in r.items():
            if k in ("solved", "time"):
                continue
            print(f"  {k} = {v}")
        print()
    if all(out[s]["solved"] for s in "ABC"):
        flag = "ALFRED{%s|%s|%s}" % (out["A"]["plaintext"], out["B"]["plaintext"],
                                     out["C"]["plaintext"])
        fh = hashlib.sha256(flag.encode()).hexdigest()
        print("FLAG:", flag)
        print("flag sha256:", fh)
        print("flag sealed match:", fh == SEALED_FLAG)


if __name__ == "__main__":
    main()

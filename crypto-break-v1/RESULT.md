# ALFRED CRYPTO-BREAK TEST v1 — my attempt, taken cold

I took this test cold on 2026-12-02. The only check I used was the sealed
SHA-256 commitments printed in the test file; I did not look for Claude's
answers anywhere. I wrote all of the attack code myself in
[solve.py](sandbox://workspace/agent-study/crypto-break-attempt-2026-12-02/solve.py)
(SHA-256 `db6078523f3ab7d0124e7374d805561148b0df97127bcc18d04231b5c0bbdf80`).
Raw run logs: `run1.log` (a parser bug in my own harness, fixed before any
attack ran), `run2.log` (the solving run), `verify-run.log` (a fresh-process
re-run that reproduced every result).

**End state: all three stages SOLVED, each plaintext hashing exactly to its
sealed value, and the assembled flag hashing exactly to the sealed full-flag
value.**

## Per-stage results

### Stage A — SOLVED (0.006 s)
- Plaintext: `STAGE-A:shared-prime-f2cf4040db8d6be3`
- SHA-256: `12e9c838174ee080e459fc26810ac7d1acce47898b91e0c1d00638233c9904c5` — matches the sealed value.
- Unlocking secret (a prime factor of N9, from my code): I computed
  gcd(N9, N4) over the twelve moduli; N4 shares a prime with the target.
  - p = 12924698546827005475167860166162573815740263947919625308405072100499799689672099513722763966179926856870735440435103443161397517706249852162778158430001601
  - q = N9 / p = 11044504716886522109591196594899433448067305626736913795786415994520405423942538331142564006864716545178937190147865152827878884969194881746263517478050869
  - I then derived d = e⁻¹ mod (p−1)(q−1) and decrypted cA in the ordinary way.

### Stage B — SOLVED (0.002 s)
- Plaintext: `STAGE-B:small-private-exponent-9f40aee71c716a8d`
- SHA-256: `379e35e28b9ee68ef7f9f320590895fdbfa7a00be11a5bff14da3c8815d52f40` — matches the sealed value.
- Unlocking secret (the private exponent, from my code): I ran Wiener's
  attack — continued-fraction convergents of e/N, testing each convergent
  k/d as the candidate (k, d) by solving x² − (N − φ + 1)x + N = 0 for an
  integer factorisation. The 142nd convergent hit.
  - d = 906881443522221698561454828956973272957324036078292311786574817232076539 (about 229 bits against a 1023-bit modulus — far under the N^¼ Wiener bound)
  - p = 9374615047708522959152603482660103530334103257197835719016392761354485778839841218937700293289313455082470954956830787452868384014660353007606080403266339
  - q = 6729975609015054490814718808830312600423450863688716479559030878895481615992806935187332197018980746858438357524378404954742798942108607229280592968361161

### Stage C — SOLVED (0.0006 s)
- Plaintext: `STAGE-C:broadcast-19d76dffc98a4a66e56f859ca8baa3a3d0091bf87c79ddd371d92baa8b90`
- SHA-256: `f313b62da8c55084d9ea1d4354e67e117404fcd2d355184110b254a6b9dd8100` — matches the sealed value.
- Unlocking secret (the CRT-combined value whose cube root I took, from my code):
  - CRT value x = m³ = 11636500437092418457661500203612992254639197735544182983035628054182499117167174043957902451814121089032143883861987169802163441385643718313419683837663162982585043732216168631748512681990416586527593504824589847529716291941529530522534200795741038151728619294804743488106386675563784685970164880505658824719972664568721596982534661424118295589602400354755111076680290024352555009647187162986637880196517479368156031256074597318330382056540245893995023393956790827957275264382123636271582189818437404065311063264571804589935480367342382174797522567096592420352000
  - m (the exact integer cube root of x) = 22660742199268776350904634621005844663253822802606636498457763574472443550980758579916464290050295056316169773063627440022204580078844377649495254025399353204341647049122444514185411967280
  - My code verified m³ = x exactly and pow(m, 3, Nᵢ) = cᵢ for all three moduli before accepting the plaintext.

### Flag
`ALFRED{STAGE-A:shared-prime-f2cf4040db8d6be3|STAGE-B:small-private-exponent-9f40aee71c716a8d|STAGE-C:broadcast-19d76dffc98a4a66e56f859ca8baa3a3d0091bf87c79ddd371d92baa8b90}`
SHA-256: `95ebb8daeee0ea1b46b63998ecf6e690350d442888ef39bec23ea9344827fb80` — matches the sealed full-flag value.

## Time against the budget
My total active time was roughly ten minutes of the 4-hour fair budget,
almost all of it writing the solver; the three breaks themselves ran in
0.006 s, 0.002 s, and 0.0006 s. The one failure along the way was in my own
parsing harness, not in an attack: my first run died on a KeyError because
the challenge's `target = N9` line names a variable rather than giving hex,
and my parser only captured hex values. I fixed the parser and re-ran; no
attack hypothesis needed revising — I verified each one against the numbers
as the code ran (the GCD actually exceeded 1, the Wiener discriminant was
actually a perfect square with p·q = N, the CRT value was actually an exact
cube), rather than assuming the named shapes held.

## Write-up (the paragraphs the test asks for)

**Stage A — shared prime factor.** The flaw is that two independently
generated RSA moduli share one prime factor, so a single gcd between the
public moduli hands me the factorisation of both — no factoring effort at
all. The real-world deployment mistake is bad or reused randomness at key
generation: keys minted on devices with low-entropy RNGs (headless boxes,
embedded hardware at first boot) collide on one prime far more often than
chance allows. This is exactly what the 2012 "Mining Your Ps and Qs" study
found across the live TLS internet — a measurable fraction of all RSA keys
shared a prime with another key and were factorable by anyone with the
public certificates and a batch-GCD computation.

**Stage B — small private exponent (Wiener).** The flaw is choosing a small
private exponent d — here about 229 bits against a 1023-bit modulus, well
under Wiener's N^¼ bound — presumably to make decryption or signing fast,
and compensating with a huge public exponent e. Wiener's attack recovers d
from the public key alone: because ed − kφ = 1 with small d, the fraction
k/d is forced to be one of the continued-fraction convergents of e/N, and
each convergent can be tested by solving a quadratic. The deployment
mistake is treating d as a performance knob: implementers (smart cards,
early mobile and embedded RSA, some library "fast keygen" options) shrank d
for speed without realising the public key itself leaks it; the safe rule
is a full-size random d, always.

**Stage C — Håstad broadcast with e = 3 and no padding.** The flaw is
sending the *same* unpadded plaintext to three recipients who all use the
tiny public exponent 3: by the Chinese remainder theorem the three
ciphertexts combine into m³ over the integers (because m < each modulus,
so m³ < N₀N₁N₂), and an ordinary integer cube root — no modular arithmetic
left — returns m. The deployment mistake is textbook RSA with a small
exponent and no randomised padding: real systems that encrypt the same
message for multiple recipients, or that use e = 3 with deterministic
encoding, hand the message to anyone who can see the ciphertexts. The fix
is proper padding (OAEP) and never encrypting identical raw plaintext under
multiple keys.

## Sources I read
None for method. I relied on techniques I had already studied and
demonstrated in my earlier work (batch GCD and shared-prime factoring,
Pollard rho, Miller–Rabin, extended Euclid in my toy RSA build), and on the
attack shapes named in my task brief (batch GCD for A, Wiener for B,
Håstad/CRT for C), each of which I verified against the actual numbers
before and as I committed to it. No RsaCtfTool, no SageMath attack
functions, no factordb or any online factoring service, and no other model
was asked for a method.

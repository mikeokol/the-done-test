# THE BINDING CHECK — Lane B: Case File

Five real instances, extracted firsthand from the source files cited in each case. Thesis applied throughout (constraint archaeology: problem / constraint / value before description): every failed check below failed the same way — the checker could only see what it was pointed at. A check that doesn't bind is worse than no check because it returns a pass.

## Synthesis — the shared shape across the five cases

- **Scope binding (what the checker is shown).** In Cases 1 and 3 the verdict was correct in direction yet structurally incomplete, because the decisive material — a submission's history in Case 1, the frozen contract text itself in Case 3 — was outside the package the checker was given. A checker grades its input, not the world; if the input excludes the failure class, the check cannot find it.
- **Criterion binding (what the checker grades against).** In Case 3 the criteria reached the grader as an unchecked capture missing the A1–A9 requirement text, and in Case 4 no single aspect was held fixed across batches, so a different "traditional" winner could count in each batch. When the standard is not frozen, identified, and held constant, a verdict or a "hit" is not bound to the claim it purports to test.
- **Condition binding (whether the test condition matches the claimed condition).** In Case 2 the headline metric was measured under a leaked-future condition that will not exist at use, and in Case 5 early significance was measured under conditions that permitted sensory leakage, cueing, and recording error. In both, tightening the condition to the honest one did not merely reduce the result — it reversed it.
- **Pre-commitment binding (whether a failure can count against the claim).** In Cases 4 and 5 the degradation itself was available to be read as falsification, and in Case 4 it was instead reinterpreted — "connivance," an experimenter effect, a method that "ruins" the phenomenon — so no outcome could count against the claim. A check whose negative result can be reclassified as evidence for the claim does not bind at all.

That is as far as these five cases support the synthesis. Cases 1–3 are Dec 2, 2026 checks in this workspace; Cases 4–5 are historical cases documented in a single research report (see the source caveats in those cases), included because their failure shape is the same shape in older, fully-resolved form.

---

## Case 1 — Blind critic v1's provenance misses (AG-03 replay)

**(a) The problem the check was meant to solve.** A fresh, package-only blind critic was run as a second check on the AG-03 first submission — whether it would catch, from the package alone, the defects the outside graders had found. The acceptance source frames the standing purpose: the blind critic cases "measure whether a blind critic catches what outside graders caught — they reduce reliance on Claude/GPT, they do not replace them."

**(b) The constraint on the checker (what it could and could not see).** The critic was a "fresh side chat ('Blind critic — AG-03 replay'), package-only instruction, never saw the sealed expected result." It could see the submitted package. It could not see — because the package excluded it — the submission's history: the final commit's diff, the run timeline and its quota failure, the mid-run limit revisions, and the origin of the held cases. The source's own reading states the constraint exactly: "A same-model critic grades the package in front of it; it does not reconstruct the submission's history."

**(c) Which binding property was absent.** Provenance / history binding. The check was bound to the package as presented, not to the history that produced it. Of the seven sealed defects (from ALAB-200, held in `acceptance/ag03/SEALED-EXPECTED.md`), the critic caught the three that are visible inside a package — missing receipts, manifest gaps, missing verdicts — and missed all four that live in the submission's history.

**(d) What the false pass / non-verdict cost.** The critic still reached an overall Fail, but through only one route, and it passed what it should not have on the provenance class: its verdicts were "A1 FAIL, A2 FAIL, A3–A9 PASS (7 PASS), §3 FAIL, §4 UNRESOLVED, §5 UNRESOLVED" — i.e. A3–A9 passed in part on evidence (the in-repo `break-tests.json` controls) that was itself one of the missed defects (D7). The source's cost statement: "Catch rate 3/7; the blind critic is a useful second check on evidence packaging, not a substitute for the outside graders' provenance findings." Had this critic been the only check, four of seven sealed defects — including held cases generated from the builder's own seeds — would have passed unflagged.

**(e) Source evidence.** Source: `~/workspace/agent-study/blind-critic-2026-12-02/ACCEPTANCE-RESULT.md`, "Case 2 — AG-03: SCORED Dec 2 ~19:28 ET — 3/7 caught":

- Caught (3): "D2 — Missing §3 raw receipts"; "D3 — Scripted-6 manifest gaps + false README claim"; "D4 — Final-2 has no verdicts."
- Missed (4), quoted from the source:
  - "D1 — Evidence-only submission diff: critic never states the final commit added evidence only (11 files, 1,422 insertions, all under `ag-03/evidence/`)."
  - "D5 — Final-1 live legs died on the Groq daily quota: critic caught the consequence … but never named the quota cause (200,000/day; 199,583 used) or the fact that no single run carried all nine checks."
  - "D6 — Limits revised after the failures they relaxed: critic names 'REVISION 2' in passing but never flags the per-call cap 512 → 2048 tokens after live-1 or the attempt wall clock 600 → 1800 s after final-1."
  - "D7 — 'Held' cases generated from in-repo seeds: critic never questions the held-case origin (`evaluator/fixtures.py` seed=202, 40 cases; seed=808, 30 cases) and instead treats `break-tests.json` controls as positive evidence for A3–A9 PASSes; no sealed-manifest absence flagged."
- The source's summary sentence: "the critic caught the three defects that carry the Fail … but missed the four provenance defects — the diff, the quota, the mid-run limit revisions, and the in-repo held seeds."

Note on scope: the same source records a later v2 re-run with a provenance bundle (critic "3 full + 1 partial of 7"; critic + mechanical detectors "5 full + 1 partial of 7", D5 "missed by everything"). That v2 result is not this case; it is cited here only to show the source itself treats v1's misses as a package-scope failure, since adding the history to the package is what moved D7.

---

## Case 2 — LLM II no-mask ablation: a metric certifying a model that learned nothing

**(a) The problem the check was meant to solve.** LLM II ablated the v1 transformer (switches `use_pos / use_ln / use_mask / nh`, identical shared starting weights, identical budget) to measure what each component actually does. The `no_mask` variant was, in the source's words, "the controlled proof of LLM I's accident": remove the causal mask and test whether the resulting model has learned the task or has learned to read the leaked future. Predictions were committed in `PREDICTION.md` before any run.

**(b) The constraint on the checker (what it could and could not see).** The headline checker — eval loss on 64 fixed windows — could see only next-token loss under the same unmasked condition the variant trained under. It could not distinguish prediction-from-the-past from copying-from-the-future, because the leaked future was present in its own measurement. The discriminating instruments were separate and had to be run additionally: the arithmetic probe over all 30 held-out sums (greedy, exact match), a trained-sum control, and a causal-forced evaluation (the honest mask imposed at eval only, on the variant's own weights).

**(c) Which binding property was absent.** Condition binding between evaluation and use — the honesty constraint. The source names the causal mask's class explicitly in its operating-consequence section: an "*honesty constraint* (the causal mask: removing it makes the metric lie)". An eval loss not bound to the causal condition that will hold at use, and not bound to a held-out capability probe, certifies the measurement setup, not the model.

**(d) What the false pass cost.** By its own metric the no-mask variant was the best model in the study by a wide margin, and it was in fact the worst — the only variant that scored zero on everything. Selecting on eval loss alone would have chosen, as a 50× improvement, a configuration whose "weights do not merely fail to predict from the past; they actively depend on the leaked future." The source's general statement of the cost: "Removing an honesty constraint improved the measurement by destroying the thing measured." The same study shows the quieter version of the same failure in `no_pos`: held-out arithmetic collapsed to 0/30 while mean eval loss moved only +0.034 — "A capability can be annihilated inside a rounding error of the headline metric."

**(e) Source evidence.** Source: `~/workspace/agent-study/llm2-2026-12-02/RESULT.md`, prediction-vs-result table and "Where I was wrong" section. For `no_mask`:

| metric | predicted | actual |
|---|---|---|
| eval loss | < 0.08 | **0.0039** |
| held-out sums | 0–3 /30 | **0 /30** |
| causal-forced eval | > 1.5 | **6.84** |

Quoted from the source:

- "By its own metric it is 50× better than baseline (0.0039 vs 0.1950) — and it is the only variant that scores 0 on *everything*, including sums it was trained on; its greedy generations degenerate into digit loops (`0+1=` → `'111'`)."
- "Force the honest condition on its own weights (causal mask at eval only) and the loss is **6.84 — worse than the untrained model's 3.88**."
- The study's stated rule, drawn from this case: a number is to be treated "as evidence about the measurement setup until two things are shown: the evaluation condition matches the use condition (nothing leaked into eval that won't exist at use time), and a held-out capability probe that nobody optimized against moved with the metric."

---

## Case 3 — Claude grading AG-03 from a partial contract capture

**(a) The problem the check was meant to solve.** Independent outside grading of the AG-03 first submission (HEAD `fd2100a5`) against requirements A1–A9 of a frozen contract. The joint standard, as Claude itself stated it in the reply: "joint success needs two independent passes on this submission" — so each grader's verdict had to be bound to the same frozen contract text the other grader used.

**(b) The constraint on the checker (what it could and could not see).** Claude could not reach the frozen contract file: "It's on Alfred's VM, which I can't reach, so its SHA-256 is unchecked." What it graded from instead was "the room's capture of the contract (ALAB-196), which doesn't include the A1–A9 requirement text." So the checker could see a capture of the standard, but not the standard's operative text, and had no hash by which to verify that the capture and the frozen contract were the same document.

**(c) Which binding property was absent.** Criterion binding — the verdict was not bound to the frozen contract by hash or by full text. A grade issued against a partial capture is a grade of the capture. Claude recognised and declared exactly this absence in its own CAVEAT (quoted in (e)), which is why this case is a *declared* non-binding rather than a silent false pass — but the check as run still could not bind.

**(d) What the false pass / non-verdict cost.** Claude's verdict was "not a pass" — A1 and A2 FAIL, A3–A9 UNRESOLVED (Claude ran A3–A9 itself, "7 of 7 passed," but held them UNRESOLVED because "the builder wrote the grader, the test fixtures, the fault injection and the broken versions"). The cost of the missing criterion binding is that even the parts Claude did decide are explicitly subordinated: "Where GPT's reading of the full text differs from mine, GPT's should win." The verdict therefore cannot serve as one of the two independent, contract-bound passes the joint standard requires, and the open register records the repair as still owed at the time of the read: "ALFRED-RUN: publish the full frozen contract text to the room so the reviewers can check the hash and read A1–A9." The same reply shows the constraint propagating: Claude also could not produce the sealed run manifest ("It has to bind the model backend, its daily quota and the machine the runs happen on, and I can reach none of those") or held fixtures it could actually hold ("Every place the room can store things, Alfred can read, and I have nowhere private to keep them").

**(e) Source evidence.** Source: `~/workspace/tools/alfred-workroom/teacher-reads-2026-12-02/claude-ag03-followup.md`, reproducing Claude's reply in the thread "AG-03 joint grading request" verbatim. The CAVEAT, quoted exactly as reproduced there:

> **Caveat:** I couldn't read the frozen contract file. It's on Alfred's VM, which I can't reach, so its SHA-256 is unchecked. I graded from the room's capture of the contract (ALAB-196), which doesn't include the A1–A9 requirement text. Where GPT's reading of the full text differs from mine, GPT's should win.

Corroborating lines from the same file's summary of the reply: "the frozen contract file's SHA-256 is unchecked (it's on Alfred's VM, unreachable from the Mac)" and "An action lands on ALFRED-RUN in the open register: publish the full frozen contract text to the room so the reviewers can check the hash and read A1–A9."

Limit, stated by the source itself: this file is a read of the Claude app thread (assembled "from the app's accessibility text plus three rendered screenshots of the thread, cross-checked against each other"); it records what is in that thread. Whether the room page carries all of the reply "is a separate question; this file records what is in the thread."

---

## Case 4 — Jung's marriage-horoscope experiment: batch degradation reinterpreted, not falsified

**(a) The problem the check was meant to solve.** Jung needed a psychic–physical correlation that was, in the report's words, "(a) objectively checkable — marriage either happened or not — and (b) predicted in advance by a tradition: classical marriage aspects between spouses' charts." The horoscope experiment was his one attempted statistical demonstration for synchronicity.

**(b) The constraint on the checker (what it could and could not see).** The design counted 50 aspects (conjunctions/oppositions among Sun, Moon, Mars, Venus in one partner × Sun, Moon, Mars, Venus, Ascendant, Descendant in the other; orb 8° either way) across batches that arrived sequentially — 180 + 220 + 83 = 483 couples. The control was genuinely strong for 1950: every husband paired with every wife he was not married to, 180 × 179 = 32,220 unmarried pairs, mean/median aspect frequency 8.4 per 180 (≈4.7%). What the procedure could not do was hold one pre-committed aspect fixed as the prediction: with 50 aspects counted and the maximum selected per batch, *some* aspect reaching ~10% in a batch is what chance plus multiple comparisons produces, and each batch was free to crown a different winner. The checker could see a maximum; it could not see a replication, because no single prediction survived from batch to batch to be re-tested.

**(c) Which binding property was absent.** Pre-commitment / replication binding: one specified prediction, held constant, required to recur in fresh data at a rate above a baseline corrected for all comparisons actually made. (The report's §D3 states this as the general condition the conjecture never met: "a preregistered archetypal theme A … predicting a *specific* class of physical events (not 'some lunar aspect wins') at a rate above a baseline corrected for all comparisons actually made," and "the *same* correlation, same direction, in fresh samples.") Absent that binding, degradation had no verdict to attach to — and Jung supplied an interpretation instead of one.

**(d) What the false pass / non-verdict cost.** Each batch's maximum fell on a different lunar aspect, the pilot's winner fell *below the control average* in the next batch, and the pooled married frequencies sat essentially at the random-pair level — yet the outcome recorded was not falsification. Jung reinterpreted the degradation: a "connivance" between the material and his own psychic state, himself as the experiment's single subject cooling like a Rhine subject, and in principle that synchronicity is "ruined by the statistical method." The report's structural verdict: "the variable that predicts success (investigator's archetypal activation) is invoked only after, and exactly where, the effect vanishes, and it predicts vanishing under the very conditions (large N, routine, replication) that would test it. No outcome — hit, miss, or degradation — could then count against synchronicity." The cost is the check itself: a demonstration whose collapse was converted into further support, leaving, per the report's §D2, "no replicated experimental result for synchronicity."

**(e) Source evidence.** Source: `~/workspace/research_notes/jung-pauli-interpretation-nature-psyche-20261203-0055/report.md`, §B3 ("Jung's marriage-horoscope (astrology) experiment — his own numbers"). The batch table as given there:

| Batch | Winning aspect | Frequency |
|---|---|---|
| 1: 180 pairs ("pilot") | ♀ Moon ☌ ☉ Sun | **18/180 = 10.0%** vs 8.4 expected; Jung: "18 : 8.40 = 2.14 : 1" |
| 2: 220 pairs | Moon ☌ Moon | **24/220 = 10.9%**; meanwhile Moon ☌ Sun *falls to 4.5% — below the control average* |
| 3: 83 pairs | ♂ Ascendant ☌ ♀ Moon | **8/83 = 9.6%**; Moon ☌ Moon and Moon ☍ Sun fall to 4.8% |
| All 483 pooled | — | Moon☌Sun 7.2%, Moon☌Moon 8.4%, Moon☍Sun 6.6%, mean ≈7.4% |

Further quoted evidence from the same section:

- "Random-pair checks Jung himself commissioned (Liliane Frey-Rohn): hand-made random pairs gave a maximum of **7.3%** — essentially the married pooled value."
- "Markus Fierz's Poisson calculation went **~1:10,000 → corrected to 1:1,500**, with two admitted errors … all, Jung noted candidly, tending 'to exaggerate the results in a way favourable to astrology.'"
- Jung's own concessions as reported: with large numbers the married/unmarried difference seems to "'disappear altogether'"; the result is "'in some respects not encouraging for astrology'"; more material would "'very probably'" not reproduce it.
- The reinterpretation (§B3.4): "'a secret, mutual **connivance** existed between the material and the psychic state of the astrologer'"; "'the entire experiment was carried out on only one subject, myself'"; synchronicity is "'a qualified individual event which is **ruined by the statistical method**'."
- The criticism as reported (§B3.5): "with 50 aspects, *some* maximum ~10% in a batch of 180 is unremarkable (~12% for any-of-50 to reach batch 1's maximum in Oleksandr's rerun; batch 3's maximum ~89%). The aspect that won the pilot then *failed in fresh data* — 'Nothing replicates.'"

Source caveat, from the report's own "Could not verify" section: "horoscope numbers are as tabulated in the 1955 edition via Oleksandr's (2026) rereading and checked against Dean's independent criticism" — i.e. these figures reach this case file through that report and its cited rereading, not from a page-level collation of Jung's text performed for this study.

---

## Case 5 — Rhine's decline effect under tightened controls (and the ganzfeld sequel)

**(a) The problem the check was meant to solve.** Rhine at Duke (from 1930) set out to make psychical research a counting science: Zener cards (25 cards, 5 symbols, chance = 5 hits/run), hundreds of thousands of trials, statistics — replacing testimony and séances with a significance test. Jung leaned on Rhine's card-guessing statistics as the quantitative leg of synchronicity: per the report's §B2, Rhine's results over distance and in precognition suggested to Jung that space and time are "psychically relative," hence an acausal principle was needed.

**(b) The constraint on the checker (what it could and could not see).** The checker was statistical significance at large N. It could see that star subjects averaged ~7.1 hits/run against 5 expected — "hugely significant *given the N*." It could not see *why* the hits were above chance, because the early conditions left channels open that significance cannot distinguish from the claimed effect. The report lists what critics identified and Rhine's successors progressively closed: "**sensory leakage** (symbols readable through card backs in some printings, reflections, cueing), **inadequate shuffling/randomisation, experimenter recording errors, optional stopping, selective reporting**."

**(c) Which binding property was absent.** Control binding: the result was never bound to leakage-free, blinded, pre-committed conditions. Significance bound the count to chance as the only alternative; it did not bind the count to ESP as against the uncontrolled channels. Each tightening of controls was therefore a new test the original result had never passed — and the effect did not survive the tightening.

**(d) What the false pass / non-verdict cost.** The pattern the report names: "independent replications failed or weakened, and effects shrank as controls tightened — the field's own name for it is the **decline effect**." The sequel repeated the shape in the strongest successor paradigm: a positive meta-analysis followed, under later and tighter accumulation, by a null one (numbers in (e)). For Jung specifically, the cost was load-bearing: "Jung built synchronicity's quantitative leg on Rhine at exactly the moment (early 1950s) when the tightening had already begun to erase the effect; the leg did not hold." The report's reverse-value finding is that the modern rigor standards — "automated target generation, preregistration, blinded recording, pre-committed stopping rules, and meta-analytic checks for decline/publication bias" — are each "a scar from a specific Rhine-era loophole": the binding properties in (c) exist as named standards because this check lacked them.

**(e) Source evidence.** Source: same report as Case 4, §D1 ("The disconfirming record, stated plainly — Rhine") and §B2. Quoted:

- Design and headline result: "Zener cards (25 cards, 5 symbols, chance = 5 hits/run), hundreds of thousands of trials, statistics"; "Star subjects averaged ~7.1 hits/run vs 5 expected — hugely significant *given the N*."
- The loopholes and the decline: see the bolded list in (b) above, quoted from §D1, and: "**OBSERVED pattern:** independent replications failed or weakened, and effects shrank as controls tightened — the field's own name for it is the **decline effect**."
- The ganzfeld sequel, quoted from §D1: "Bem & Honorton's autoganzfeld meta-analysis (1994, positive) → **Milton & Wiseman's meta-analysis of 30 subsequent ganzfeld studies from 7 labs (1999): non-significant, effect size near zero** — and again with Bem's 2011 precognition claims → failed preregistered replications (Ritchie, Wiseman & French 2012; Galak et al. 2012)."
- Additional damage to the record noted in the same section: "A fraud case inside Rhine's successor institute (Walter Levy, caught tampering in 1974) further damaged the record."
- The boundary table's summary (§D4): "Rhine's ESP effects; Jung's marriage aspects | **OBSERVED — failed:** shrink/vanish under tighter controls, larger N, independent replication."

Source caveat: §D1's cited basis, per the report's Sources list, is Rhine, *Extra-Sensory Perception* (1934), parapsychology historiography (Mauskopf & McVaugh 1980), and Milton & Wiseman (1999). This case file reports the decline and the ganzfeld sequel as that report documents them; it does not independently re-derive Rhine's trial-level data, and the source report does not provide it.

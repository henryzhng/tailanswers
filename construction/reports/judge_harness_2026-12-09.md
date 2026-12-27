# Judge harness: investigation and recommendation (pilot domains ANI, FOD, TOL)

> Code, prompt and notebook paths in this report refer to git tag `pre-cleanup-2026-12-10` (removed from the working tree on 2026-12-10); the data paths are unchanged.

**Status: final, 2026-12-09 (EST).** The reference labels are the assistant's and are not human-verified (see Limitations).
Chronology and every decision: `data/experiments/LAB_LOG.md`. Tables: `notebooks/03_judge_harness.ipynb`.

## Summary

- **Why injera and blancmange got through:**
  - Production's "Question / Proposed answer" framing leads both judges to assert a reason to accept ("Pita is a well-known unleavened flatbread").
  - The "judge from the listed senses" rule turns a gloss that is silent on a property into a block on the judges' own knowledge.
- **Your hypothesis holds for the probe but doesn't generalise.** Asked "Is injera an unleavened flatbread?", the same models get it right. On representative data, though, the bare direct question is *worse* than production (correct .78 against .86), so it was not adopted.
- **Best fix found: constraint decomposition with the senses (F1).**
  - The judges check each requirement of the question, and code combines the checks.
  - Lowest false-accept rate on dev, OOD and the frozen test.
  - On test, against the current pipeline: **−4.9 pp false accepts [−9.7, −1.2]**, the only significant difference in the study, at 30% less judge compute.
- **Round 2 doesn't pay for itself as designed.** It doesn't reduce false accepts; it buys about 2 pp of recall and turns unresolved items into rejects, at about 3× judge compute.
- **A single Qwen-thinking tie-break on disagreements does as well.** F1 plus this tie-break (F2) matches the current pipeline's accuracy on every set (no significant difference). It leaves 0.3% unresolved instead of 2.6%, and costs 12–22% fewer tokens in the lab and 25% less wall time on the full re-judge.
- **Evidence helps when the prompt says how to use it:** identity from the senses, properties from the judge's knowledge. Always show it to both judges; your mixed panel and "senses only for rare words" were worse on every set.
- **Re-judge of the 13,994 judged pilot answers with F2:**
  - 11.8% of verdicts change; accepted answers fall 3% and gate-passing questions go from 269 to 260.
  - Wrong accepts are estimated down by a fifth (520 → 406) with almost no loss of right ones, but the interval includes zero.
  - New rejects are mostly right. New accepts are mostly wrong and concentrated in Tools, where they come from the leaf-scope question.
- **The largest remaining source of error is question specification, not judging:** hidden leaf scope, exclusion notes written for partitioning, contingent properties ("digital measuring device"), and vague requirements ("pastry dessert"). Recommended fixes: self-contained questions, and a critic review of each question's decomposition.
- **Your decisions are needed before rubric v3 goes into production** (listed under Recommendation 6 and the open questions). Generation stays paused.

## The questions

1. Why do both judges accept answers that fit the parent category but fail the question's specific requirement (injera as an "unleavened flatbread", blancmange and mousse as "pastry desserts")?
2. Does round 2 justify its compute cost?
3. Does breaking a question into explicit requirements ("constraint decomposition") improve property-question judgments?
4. Does Wiktionary evidence help, or does it introduce misleading context?
5. Owner's idea: should one judge see the evidence and the other not?

## Setup

- **Judges:** the production pair, Qwen3.8-27B-FP8 and Gemma-4-31B-it QAT. No other models were used, and the harness was the only thing changed.
- **Settings:** single-round variants run at temperature 0 without thinking. Thinking variants use round 2's sampling settings (temperature 0.6, up to 7,000 tokens).
- **Reference labels:** yes, no or ambiguous for each item, written by Claude (the assistant) blind to every judge output.
  - They come from **one annotator and are not human-verified.**
  - Ambiguous items are excluded from metrics.
  - Items whose label depends on a leaf's exclusion note are flagged.

| Set | Items | Role |
|---|---|---|
| dev `lab-01` | 300, stratified from the three pilot runs | iteration; judge traces were read |
| OOD `lab-03-ood` | 176: 26 hand-written questions from 8 domains the pilot never built, answers from the pipeline's own explorers | selection and monitoring; scores only, traces never read |
| test `lab-02-test` | 201, stratified, disjoint from dev | frozen: candidates fixed before scoring, scored once |
| probe `probe-01` | 86: every judged answer to "unleavened flatbread" and "pastry dessert" | illustration only (hand-picked) |

**How the numbers are computed:**
- **Weighting:** dev and test metrics are population-weighted, since the samples over-represent narrow questions and round-2 items; OOD and probe are unweighted.
- **Pair rule (as in production):** accept only when both judges accept, reject only when both reject, otherwise unresolved.
- **False-accept rate:** the share of truly wrong answers that get accepted.
- **Recall:** the share of truly correct answers that get accepted.
- **Cost:** completion tokens per item, both judges together. Decode dominates GPU time.
- **Intervals:** 95% bootstrap intervals that resample whole questions, since answers to the same question are correlated.

## Findings

### 1. Why the narrow-question false accepts happen

**How often:**
- On the dev set, production accepts on broad questions (letter, combo, plain category) agree with the reference 95% of the time.
- Accepts on narrow questions (property or sub-category) agree only 82% of the time. Rejects agree 96–100%.
- Weighted, about **10% of production-accepted seed answers are wrong** and about 10% more are genuinely ambiguous. Both concentrate on narrow questions.

**Mechanism 1: the production framing invites the judges to make up a reason to accept.**
- Given "Question: Name an unleavened flatbread / Proposed answer: pita", both judges assert "Pita is a well-known unleavened flatbread".
- They did this even for injera, whose own evidence line says "made from **fermented** teff flour".
- Asked directly ("Is 'pita' an unleavened flatbread?"), the same models answer correctly. On the probe, pair false accepts fall from 17/69 to 4/69 with the senses and 1/69 without.

**Mechanism 2: "Judge from the listed senses" turns the dictionary into a ceiling.**
- Glosses rarely state properties such as leavening, diet or habitat.
- With the senses shown, judges answer "uncertain" because "the definition does not specify whether it is leavened".
- The rule existed to stop judges inventing meanings, but it also stops them using knowledge they need for property checks.

**The bare direct question does not generalise (negative result).**
- On the representative dev set it is *worse* than production: weighted correct .78 with the senses and .68 without, against .86.
- With the senses, it accepts too readily on broad questions.
- It fixed exactly the hand-picked questions that suggested it, which is a textbook overfitting trap.

**On representative data, the probe's mechanism is only part of the story.**
- Production's wrong accepts on dev narrow questions mostly do follow the probe pattern, ignoring the property: marmalade as a "fruit-based dessert", treefrog as "semi-aquatic", ouzo as "fermented".
- But the decomposed design makes about as many wrong accepts of other kinds. So dev narrow-question accept precision is almost unchanged: .824 for production round 1, .835 for decomposed round 1 (see 3).

### 2. Round 2: cost and value

**Cost:** round 2 took 28%, 41% and 59% of each pilot domain's wall time (Animals, Food, Tools) while handling 5–14% of answers. That's about 12× the cost per answer of round 1.

**Value:**

| Dev, weighted | Correct | False-accept rate | Recall | Unresolved | Tokens per item |
|---|---|---|---|---|---|
| Production round 1 | .862 | .127 | .967 | .080 | 140 |
| + production round 2 (current pipeline) | .917 | .130 | .985 | .022 | 420 |

- **Round 2 does not reduce false accepts.** It adds about 2 pp of recall and turns most unresolved items into rejects.
- The pipeline already treats unresolved like rejected (no seed, reward 0), so most of round 2's gain in "correct" changes nothing downstream.
- **What it really buys:** about 2.6% more accepted seed answers (precision about 90%), at roughly 3× judge compute.
- **On the items it handles, it is accurate.** Precision of round-2 accepts on dev is about .90, and no cheaper non-thinking tie-breaker matched it.
- **A cheaper second stage works as well:** a single thinking judge (Qwen) breaking ties, instead of both judges thinking. See 5.

### 3. Constraint decomposition

**How it works:**
- Each question is decomposed once into explicit requirements. "Name an unleavened flatbread" becomes: it is a flatbread; it is unleavened; it is not excluded by the leaf note.
- Narrow questions are split by Qwen at temperature 0; broad questions get "It is a *noun*".
- The judge checks each requirement against the sense it picked. Code, not the model, combines the checks: any "no" rejects, all "yes" accepts.
- The decompositions are stored per question, so they can be audited.

**Results:**
- **Best single-round design on every set.**
  - dev, weighted: correct .877–.895, false-accept rate .062–.089, recall .94–.95;
  - OOD: correct .93, false-accept rate .000, recall .96;
  - production round 1 for comparison: dev .862 / .127 / .967; OOD .908 / .050 / .946.
- **Fixes the probe failure:** 3 false accepts out of 69, against 17 for production.
- **The false-accept reduction points the same way on dev, OOD and the probe, but isn't significant on dev or OOD alone.** Against production round 1: dev −4.0 pp [−10.6, +1.9]; OOD −5.0 pp [−11.1, 0.0].
- **It removes one error class and exposes another.**
  - Fixed: production's "property ignored" accepts (marmalade, treefrog, ouzo).
  - New: scope accepts, e.g. "mop" as a "tool with a long handle" or "mill" as a "tool with metal blades", both under the farm-tool leaf.
  - Knowledge slips: lemon and date as "fruit with edible seeds", a tern "nests on cliffs".
- **The scope cases are a specification question, not a judging one: does a question's hidden leaf restrict its answers?**
  - decompose-v2 says yes: the leaf definition is a requirement for every question.
  - decompose-v3 says only for broad questions.
  - v2 and v3 tie within noise, pointing opposite ways on dev and OOD. I kept v3 on the principle "no requirements the question doesn't state".
  - **My own labels are inconsistent on this.** "hatchet" is labelled a correct "cutting tool", but "mop" and "mill" are labelled wrong. Your decision is needed (see open questions); the label sets can then be fixed and v2/v3 re-scored in seconds.
  - **The v2/v3 difference is entirely a Tools effect.** On dev, v2 and v3 give identical results in Animals and Food. In Tools, v3 has false-accept rate .148 and recall .972, against v2's .082 and .889.
  - Tools questions are often generated under one leaf but phrased more broadly, e.g. "Name a tool with a long handle" under *garden/farm tools*.
  - **The clean fix is in question generation:** make every question self-contained ("Name a garden tool with a long handle"), so that the plain reading and the hidden leaf can't disagree. Then v2 and v3 coincide.
- **By domain** (dev, OOD and test pooled, unweighted), F1's false-accept rate against the current pipeline's:
  - Animals: .023 vs .114;
  - Food: .048 vs .145;
  - Tools: .106 vs .096, no improvement, for the scope reason above.
  - The OOD domains have too few wrong answers to say.
- **A bug caught before judging:** the first decomposer (v1) split leaf definitions into AND-chains of alternatives ("it is a snake AND a lizard AND a turtle"). It was discarded before any judge ran; the file is kept for the record.

### 4. Evidence: help or mislead?

**It depends on whether the prompt says how to use it.**

| | With senses | Without senses |
|---|---|---|
| Decomposed, dev (weighted) | correct .895, false-accept rate .062, recall .938 | correct .799, false-accept rate .098, recall .829 |
| Decomposed, OOD | correct .915, false-accept rate .000 | correct .804, false-accept rate .117 |
| Bare direct question, dev | 52 items helped | 55 items hurt |

- In the decomposed design, the senses help in every slice: rare and common answers, broad and narrow questions.
- In the bare direct framing they are a wash.

**Where they help:** identifying what rare words mean ("hackee" is a chipmunk, "lintwhite" a linnet). Without the senses, Gemma says it knows only 47% of words missing from the frequency list. Qwen claims 91%, which isn't credible, so judges' self-reported recognition can't be used as a switch either.

**Where they mislead:** when a rule makes the gloss the only allowed source of facts. The fix is in the instructions:
- the senses identify *what the word refers to*;
- the judge's own knowledge decides the *properties*;
- "a sense that doesn't mention a property is not evidence either way".

**Senses only for rare words** (Zipf ≤ 2.5 or missing; simulated from the two runs) is worse than always showing them:

| Decomposed | Dev: correct / false-accept rate | OOD: correct / false-accept rate |
|---|---|---|
| Senses always | .895 / .062 | .915 / .000 |
| Senses only for rare words | .834 / .092 | .837 / .083 |

So the senses help with common words too, as long as the prompt says how to use them. **Recommendation: always show them.**

### 5. One judge with the senses, one without (owner's idea)

Simulated from the same runs, so the judges are the same and only the input differs.

| Decomposed, dev (weighted) | Correct | False-accept rate | Recall | Unresolved |
|---|---|---|---|---|
| Both with senses | .895 | .062 | .938 | .058 |
| Qwen with, Gemma without | .836 | .069 | .883 | .124 |
| Gemma with, Qwen without | .816 | .065 | .829 | .142 |

- **Worse than both-with-senses on every metric.** The judge without senses loses correct rare answers, which the benchmark exists to reward.
- It doesn't push false accepts below the both-with-senses panel, because the two judges' errors aren't independent enough.
- It's not a bad idea in principle (dividing labour under unanimity), but it doesn't pay off with these models.

### 6. Second-stage options (round-2 replacement)

All simulated from stored outputs, without extra GPU time.

| Policy | Dev: correct / false-accept rate / recall / tokens | OOD: correct / false-accept rate / recall / tokens |
|---|---|---|
| Current pipeline (production → round 2, both judges) | .917 / .130 / .985 / 420 | .948 / .050 / .957 / 301 |
| **F2:** decomposed → Qwen-thinking tie-break | .938 / .100 / .971 / 328 | .967 / .033 / .968 / 323 |
| A: decomposed → both judges thinking | .916 / .093 / .966 / 507 | .961 / .017 / .968 / 514 |
| Thinking for everyone | .908 / .049 / .945 / 1,603 | .928 / .017 / .914 / 1,402 |
| B: also escalate narrow-question accepts (**rejected**) | .907 / .070 / .946 / 783 | .928 / .017 / .914 / 1,016 |

- **B helped dev and hurt OOD,** so it was reverted. That's the anti-overfitting rule working as intended.
- **Gemma as sole tie-breaker is worse:** dev false-accept rate .130 at higher cost. Qwen thinks in about 580 tokens per item, Gemma in about 1,270.
- **F2 against the current pipeline:** not significantly different on any metric.
  - correct: dev +3.2 pp [−0.4, +7.0]; OOD +2.0 [−1.3, +5.5];
  - false-accept rate: dev −2.9 [−9.8, +3.0]; OOD −1.7 [−9.3, +5.9];
  - recall: dev −1.3 [−5.4, +1.8]; OOD +1.1 [0.0, +3.5];
  - cost: about 20% lower on dev, about the same on OOD.

### 7. Frozen test set

The candidates were fixed in the log before this set was scored, and it was scored once. Population-weighted, 167 clear items:

| Policy | Correct | False-accept rate | Recall | Unresolved | Tokens per item |
|---|---|---|---|---|---|
| Production round 1 | .881 | .079 | .960 | .080 | 140 |
| **Current pipeline** (production → round 2, both judges) | .932 | .085 | .972 | .026 | 365 |
| **F1** decomposed v3 + senses, single round | .913 | **.040** | .964 | .061 | **254** |
| **F2** F1 → Qwen-thinking tie-break on disagreements | **.953** | .069 | .973 | **.003** | 322 |

**Paired against the current pipeline** (95% intervals, resampling questions):
- **F1:** false-accept rate **−4.9 pp [−9.7, −1.2]**, the only significant difference in the study; recall −1.0 pp [−3.0, +0.7]; correct −1.7 pp [−4.9, +1.2]; 30% less judge compute.
- **F2:** correct +2.7 pp [−0.3, +5.8]; false-accept rate −1.7 pp [−7.3, +3.9]; recall +0.4 pp [−1.7, +2.6]; 12% less compute.

**On narrow questions,** false-accept rates were F1 .000, F2 .028, pipeline .072 and production round 1 .059.

**What the errors are:**
- Six of the pipeline's seven test false accepts **ignore the question's property**: jaguarundi as "nocturnal", toad as "semi-aquatic", shears as "battery-powered", crystal as a "container made of glass", dill as a "powdered spice", turnip as having "edible flowers". F1 accepts none of the six.
- **F2's extra false accepts all come from the tie-break stage:** spatula, molder, turnip, and stool as a "container".
- **All three policies reject** leveret and broodmare (the "age/sex terms" spec question) and chigger.
- **All three accept** garland and cartouche as containers. Those two labels of mine may be wrong; they're on the spot-check sheet.

**Across the three independent sets (dev, OOD, test), the ordering is the same:**
- **F1** has the lowest false-accept rate on all three.
- **The current pipeline** has the highest false-accept rate on all three.
- **F2** is the most often correct and leaves the fewest items unresolved on all three.
- **F1 and F2** cost less than the pipeline on dev and test, and about the same on OOD.

### 8. Re-judge of the three pilot domains with F2

**What was run:**
- Every answer production sent to the judges: 13,994, of which 13,326 are answers and 668 controls, across 341 questions.
- The other 3,374 pilot answers were rejected before judging (unattested, wrong form) and are unaffected; that's why the total is not the ~17k pilot answers.
- Outputs are in `data/experiments/rejudge-v3/`; the pilot runs were only read.
- **Check:** the run reproduces the lab's F2 verdicts on all 501 dev and test items, so sections 2–7 describe this run.

**Verdict changes** (answers only; rows production, columns F2):

| | → accept | → reject | → unresolved | Total |
|---|---|---|---|---|
| accept | 7,325 | **669** | 98 | 8,092 |
| reject | **341** | 4,408 | 26 | 4,775 |
| unresolved | 196 | 248 | 15 | 459 |
| Total | 7,862 | 5,325 | 139 | 13,326 |

- **11.8% of verdicts change.** Accepted answers fall 2.8%; unresolved answers fall from 459 to 139.
- **Changes concentrate on narrow questions and on Tools:**

| Flip rate | Broad questions | Narrow questions |
|---|---|---|
| Animals | 2.1% | 9.6% |
| Food | 6.9% | 12.7% |
| Tools | 11.9% | **24.5%** |

**What the blind labels say about the changes** (dev and test items in each cell, unweighted; dev was used for iteration):

| Change | Label no | Label yes | Ambiguous |
|---|---|---|---|
| accept → reject | 12 | 5 | 17 |
| reject → accept | 6 | 1 | 3 |
| unresolved → accept | 5 | 3 | 11 |
| unresolved → reject | 18 | 3 | 8 |

- **New rejects are mostly right.** They are production's property-ignored accepts. Examples:
  - all four motivating errors: injera and pita as "unleavened flatbread", blancmange and mousse as "pastry dessert", each rejected unanimously in round 1;
  - lasagna as "served in a bowl", ciabatta as a "grilled flatbread", cupcake as a "pastry dessert", marmalade as a "fruit-based dessert".
- **New accepts are mostly wrong** (6 of 7 clear labels), and 238 of the 341 are Tools narrow questions.
  - **Most are the scope question again:** mallet, awl, adze and cleaver as a "tool with a handle" under the farm-tool leaf; axe, saw and scalpel as a "handheld cutting tool" under the kitchen-tool leaf.
  - These are right by plain reading and wrong if the hidden leaf binds.
  - A few are wrong under any reading: partisan (a polearm) as a "tool with a long handle", suction as a "temporary fastener".
- **Some new rejects are over-strict** (my reading of a random sample of 20 per direction, not labels):
  - cranberry and mulberry as "dried fruit";
  - decanter as a "liquid container": both judges applied the containers leaf's exclusion note ("tableware used at the table"). v3 applies exclusion notes more strictly than production, so open question 2 matters more under v3.

**Estimated effect on the pilot's accepted answers** (gate-passing questions, about 12.3k answers, population-weighted from the dev and test labels):

| Accepted answers whose label is | Production | F2 | Change [95% interval] |
|---|---|---|---|
| no (wrong) | 520 | 406 | **−114** [−362, +97] |
| yes (right) | 6,182 | 6,132 | −50 [−222, +77] |
| ambiguous | 883 | 784 | −99 [−258, +62] |

- So about a fifth fewer wrong accepts and almost no loss of right ones, but **the interval includes zero.**
- The test set alone gives −75 [−301, +164] wrong accepts.
- This matches section 7: F2's advantage over the pipeline in false accepts is in the right direction but not significant.

**Controls:** 5 of 668 accepted, against 3 for production. Both new ones come from the Tools scope effect:
- "dumper" (a small building-site vehicle) as a "tool with a handle";
- "cootie" (rare sense: a kind of telegraph key) as a "tool made of metal".
- Both are farm-tool-leaf questions, and v3 no longer shows the judges that leaf for narrow questions.

**Quality gates:** passing questions fall from 269 to 260 (12 lost, 3 gained).
- **Lost** (10 of the 12 narrow): the stricter check leaves too few accepted answers. Most look like correct strictness:
  - "semi-aquatic amphibian" loses axolotl, mudpuppy and olm (fully aquatic), toad and treefrog;
  - "chocolate confection" loses toffee, caramel, nougat and fondant;
  - "unleavened flatbread" and "grilled flatbread" lose injera, pita and ciabatta.
- **Contingent-property questions collapse:**
  - "digital measuring device" falls from 38 accepted answers to 4: thermometers, barometers, stopwatches and calipers can be digital but aren't by definition;
  - "wooden cooking utensil" loses spatula, ladle and whisk.
  - The question is the problem here, not the judge. Failing the gate is the right outcome, and the critic should catch such questions (Recommendation 5).
- **Gained:** three Tools questions, two through the scope effect:
  - "handheld cutting tool" under kitchen tools: 9 → 29 accepted, adding axe, saw, scythe and scalpel;
  - "metal instrument with two hinged arms" under medical instruments: 4 → 16, adding pliers, shears and compasses.

**Compute, same answers:**

| | Round 1 | Round 2 / tie-break | Total wall time | Completion tokens |
|---|---|---|---|---|
| Production (pilot runs) | 116 min | 135 min | 251 min | 5.21 M |
| F2 (re-judge) | 150 min, plus 1 min to decompose | 37 min | **188 min (−25%)** | **4.41 M (−15%)** |

- The decomposed round 1 costs 29% more than production's (longer prompt, one check per requirement).
- The single-judge tie-break costs 73% less than the two-judge round 2.
- Both harnesses escalate about 10% of answers: 1,392 against 1,411.
- **Caveats:** production ran domain by domain, the re-judge as one batch. The re-judge also skipped about 1,000 requests already cached by the lab runs (about 4% of round 1).

**What this means for the pilot data:**
- Under F2, the three domains keep 260 gate-passing questions and 7,862 accepted answers, both about 3% fewer.
- The Animals and Food changes are mostly the intended fix.
- **Don't trust the Tools numbers under either harness until scope (open question 1) is decided.** A quarter of Tools narrow-question verdicts depend on it.
- If you choose the v2 scope rule, re-judging takes about 2 GPU hours, since only narrow-question prompts change.

## Recommendation: rubric v3

**1. Round 1: decomposed requirements, with the senses, both judges.**
- Each question's requirements are written once, stored with the question, and reviewed by the critic.
- The judge picks the sense that identifies the word, then checks each requirement from its own knowledge. A gloss that is silent on a property is not evidence either way.
- **Code, not the model, combines the checks.**
- *Why:* lowest false-accept rate on all three independent sets, and the only significant improvement on the frozen test. It removes the "property ignored" error class, and leaves a per-requirement audit trail.

**2. Replace the two-judge thinking round 2 with a single Qwen-thinking tie-break on disagreements.**
- *Why:* on every set, the current round 2 did not reduce false accepts.
- A Qwen-only tie-break gives the same accuracy as the full round 2. Combined with item 1 (= F2), the total judge compute is 12–22% lower than the current pipeline's (test, dev), while matching its accuracy everywhere and leaving 0.3% unresolved instead of 2.6%.
- On the full re-judge of the pilot (section 8): 25% less judge wall time (188 against 251 min) and 15% fewer completion tokens.
- Gemma as sole tie-breaker is worse and twice as long-winded.

**3. Use the two stages differently.**
- **Seed answers:** round-1-unanimous accepts only (F1's precision: false-accept rate .040 on test).
- **Scoring model answers:** the tie-break decides the rest (F2: almost nothing unresolved, so fewer correct rare answers scored 0).
- Precision matters more for seeds; scoring also needs coverage.
- This costs nothing extra: same run, with tie-break-decided items flagged.

**4. Always show the Wiktionary senses, to both judges.** Hiding them from one judge, or showing them only for rare words, was worse on every set.

**5. Fix question generation; this is now the larger source of error.**
- **Make questions self-contained:** name the leaf in the text, e.g. "garden tool with a long handle". This removes the scope ambiguity behind Tools' residual errors and the v2/v3 split.
- **Have the critic review each question's decomposition,** and reject questions with a vague requirement ("pastry dessert", "grilled flatbread"). About a quarter of narrow-question answers were genuinely ambiguous to label.
- **Reject contingent-property questions,** where the property can hold but isn't part of what the word means: "digital measuring device", "wooden cooking utensil", "dried fruit". Under v3 they lose most of their answers at the gates (section 8); under production they accepted answers by possibility.

**6. Before wiring v3 in:**
- decide the spec questions below;
- check the spot-check sheet;
- approve or reject the pending variant-name fix (shortened names and spelling variants, from 2026-12-09 00:30);
- **don't** resume generation on the 9 remaining domains with the current harness.

**What to expect:** "as accurate, cheaper, more transparent, and clearly better on the narrow-property failure mode". Not "much more accurate overall" on representative data: most single comparisons are within noise at these sample sizes.

## Open questions for you (specification, not judging)

1. **Scope:** does a question's hidden leaf restrict its answers?
   - Example: is "mop" a correct "tool with a long handle" when the question came from the garden/farm-tool leaf?
   - This decides decompose v2 against v3, and which of my labels need fixing.
2. **Leaf exclusions written for partitioning:**
   - "Kitchen utensils (own leaf)" makes "peeler" a wrong "tool with a handle".
   - Should such notes bind answers, or only steer question generation?
   - v3 applies them more strictly than production: "decanter" is rejected as a "liquid container" because of the containers leaf's note "tableware used at the table".
3. **"Generic terms for age or sex":** both judges read tomcat, tigress, oxen and bullock as excluded. I labelled the species-specific ones (tomcat, tigress) as fine.
4. **Culinary vs botanical:** judges reasoned botanically on chili, pimiento and corn despite "in the culinary sense".
5. **Fuzzy questions:** about a quarter of narrow-question answers were genuinely ambiguous to label ("pastry dessert", "grilled flatbread", "domestic bird").
   - That's a question-generation problem.
   - Suggestion: have the critic review each question's decomposition, and reject questions with a vague requirement.

## Limitations

- **One annotator, not human-verified.** Spot-check sheet: `reports/label_spotcheck_2026-12-09.md` (52 items: scope cases, items where the harnesses disagree with my label, leaf-exclusion cases, and random clear and ambiguous labels).
- **Small samples:** dev 245 clear items, OOD 153, test 167. OOD has only 60 "no" items, so its false-accept rates rest on 0–3 items.
- **Re-judge estimates** (section 8) cover gate-passing questions only, since the reference sets were sampled from them. They pool dev, which was used for iteration, with test; the test-only estimate is also given.
- **Population weights:** a few broad-question items carry large weight, which widens the intervals.
- **Multiple comparisons:**
  - single-round variants: 7, plus "nodef" on the probe only;
  - thinking variants: 1;
  - escalation policies simulated: 5 (A, B, Qwen-only and Gemma-only tie-breaks, think-for-everyone).
  - Final candidates were frozen before the test set was scored.

## What was tried (lineage)

1. Production.
2. Direct question with and without the senses: owner's hypothesis. Fixed the probe; did not generalise.
3. Grounded direct question: senses for identity, knowledge for properties.
4. Decomposed v2 with and without the senses.
5. Decomposed v3: the leaf definition only for broad questions.
6. Decomposed v3 with thinking.
7. Cascades A, B (rejected), C-Qwen (= F2) and C-Gemma.

Frozen for the test set: **F1** (decomposed v3, single round) and **F2** (F1 plus Qwen-thinking tie-break), against production round 1 and the current pipeline.

## Files

- **Experiment data:** `data/experiments/{lab-01, lab-02-test, lab-03-ood, probe-01, rejudge-v3}/`, each with items, reference labels (not rejudge-v3), results, decompositions, config and LLM log.
- **Re-judge outputs:** `rejudge-v3/verdicts.jsonl` (one row per answer, both verdicts and F2's rationales), `flips.jsonl`, `gates.jsonl` (production and F2 gate results per question) and `summary.json`.
- **Prompts:** `prompts/lab/`.
- **Code:** `rarebench/judge_lab.py`, `rarebench/lab_metrics.py`, and the scripts `run_judge_lab.py`, `sample_reference_set.py`, `build_ood_set.py`, `analyze_rejudge.py` and `run_test_and_rejudge_chain.sh`.
- **Tests:** `tests/test_judge_lab.py`, `tests/test_lab_metrics.py`.
- **Production is untouched:** `rarebench/judge.py`, the `judge_v2_*` prompts and `data/runs/*` were not modified.

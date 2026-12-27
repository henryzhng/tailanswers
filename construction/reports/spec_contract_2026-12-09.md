# Spec decision: the question text is the contract

> Code, prompt and notebook paths in this report refer to git tag `pre-cleanup-2026-12-10` (removed from the working tree on 2026-12-10); the data paths are unchanged.

**Status: draft for your review (2026-12-09, EST).** It follows `reports/judge_harness_2026-12-09.md`. Labels and classifications are the assistant's and are not human-verified.

## The decision (yours)

- **Answers are judged against the question as written.**
- **The judges never see** the leaf, its definition or its exclusion notes.
- **Questions carry no notes** (no parentheses, no "in the culinary sense").
- **A question that would need a note to be fair is not generated.** Fairness is fixed in generation (taxonomy, proposer, critic), not in judging.
- **Definitions and exclusion notes still matter:** they steer which questions get generated, and keep the leaves from overlapping.

## 1. How many pilot questions drift from their leaf

**Drift** means the question as written admits answers outside its leaf, or answers its exclusion note removes, so judging by the text and judging by the leaf disagree.
- I classified all 341 pilot questions and the 26 out-of-domain (OOD) questions by hand, from the question text and the taxonomy only, without judge outputs.
- **Clear:** common answers fall outside the leaf (a cup for "liquid container").
- **Marginal:** only edge answers do, or it depends on how loosely the words are read.

| | Questions | Clear | Marginal | None |
|---|---|---|---|---|
| Animals | 114 | 0 | 0 | 114 |
| Food | 114 | 0 | 11 | 103 |
| Tools | 113 | **33** | 17 | 63 |
| OOD (hand-written) | 26 | 1 | 2 | 23 |

**Where the drift comes from:**
- **Broad questions inherit it from the taxonomy.** They use the leaf's `question_noun`, so they drift whenever that noun's plain reading is wider than the leaf.
  - **Clear:** Containers. "container" admits cups, jugs and decanters (excluded as tableware) and pots (excluded as kitchen utensils). All 14 broad container questions are affected.
  - **Marginal:** "kitchen utensil" (forks and spoons), "hand tool" (whisk, scalpel), "dish" (desserts).
- **Narrow questions get it from the proposer, which drops the leaf noun.**
  - Examples: "tool with a handle" instead of "garden tool with a handle", and "handheld cutting tool" or "metal instrument with two hinged arms" without "kitchen" or "medical".
  - There are 19 clear cases (5 garden/farm tools, 8 containers, 2 hand tools, 2 kitchen, 1 medical, and "fastener" under machine parts) and 6 marginal ones.
- **OOD:** "landform created by a river" admits delta and oxbow, which the earth-science leaf excludes as coastal features and bodies of water.

**Not drift, but affected by "no notes":**
- **Fruit and vegetable questions (32):** their culinary-sense notes go away, so "fruit" and "vegetable" are read in both everyday and botanical senses.
- **Mammal questions (24):** the age/sex note goes away (bull, tigress, leveret).

**Contingent or weakly narrowing properties** (a separate problem, classified at the same time): 14 clear and 25 marginal of the 147 narrow questions.
- Contingent: "digital measuring device", "wooden cooking utensil", "metal container".
- Weakly narrowing: "tool with a handle", "metal fastener", "cake that is baked".

File: `data/experiments/spec-contract/question_drift.jsonl` (script `scripts/lab/classify_question_drift.py`), with a reason for every flagged question.

## 2. Relabel and rescore

**Rules, written before relabelling:**
- **R1:** ignore the leaf, its definition and its notes; label by the question as written.
- **R2:** for a category word with two common readings (culinary or botanical fruit), the answer is yes if correct under either reading. This is your decision; my first draft made technical-only answers ambiguous, and no reviewed label depended on the difference.
- **R3:** a term for a member of a kind by age, sex, life stage or role (bull, tigress, poler) counts as that kind. I decided this at your request; see the decisions section.

**What was reviewed:** 136 items, all labelled no or ambiguous and in a drifting, fruit/vegetable or mammal question, or carrying a leaf-rule flag. Hidden notes only remove answers, so yes labels can't change.
- **16 labels changed:** 10 dev, 6 test, 0 OOD.
  - To yes: peeler, whisk and corkscrew as a "tool with a handle"; mop; cruet and mug as containers; bull, bullock and poler.
  - To ambiguous: cake as a "dish", glassware, mill, a metal dish, spatula, harvester and silo.
- **R2 changed nothing in these samples.** Eggplant stays wrong as a "fruit that grows on a vine": it doesn't grow on a vine.
- **Not fully blind:** I had seen some judge outputs earlier (dev traces; the test error list, e.g. spatula).
- The originals are kept. New file: `reference_labels_contract.jsonl` in each set; script `scripts/lab/relabel_contract.py`.

**Rescore** (dev and test weighted, OOD unweighted; correct / false-accept rate / recall):

| Policy | Dev, old labels | Dev, new labels | Test, old labels | Test, new labels |
|---|---|---|---|---|
| Current pipeline | .917 / .130 / .985 | .902 / .139 / .962 | .932 / .085 / .972 | .928 / .088 / .963 |
| v2, single round | .895 / .062 / .938 | .880 / .067 / .913 | – | – |
| v3, single round (F1) | .877 / .089 / .948 | .875 / .075 / .931 | .913 / .040 / .964 | .909 / .041 / .947 |
| F2 (v3 + Qwen tie-break) | .938 / .100 / .971 | .934 / .087 / .953 | .953 / .069 / .973 | .949 / .055 / .957 |

OOD is unchanged: no OOD label changed.

**What this shows:**
- **The relabel moves every policy by 2 points or less.** Recall drops slightly everywhere, because every harness tested still shows the judges the leaf notes and rejects the newly correct answers (mop, mug, peeler).
- **v2 and v3 still tie under the new labels.** Neither follows the rule, so the v2/v3 choice is moot: the rule calls for a judge without notes (v4, section 3).
- **v3's remaining Tools false accepts are not scope cases.** They are knowledge or sense slips: plug as a "wooden fastener", sluicegate as a "machine part", shell as a "cylindrical container", cloche as a "container made of glass". Two more, garland and cartouche as containers, are labels I already flagged as doubtful.
- **This corrects section 8 of the harness report.** In the full re-judge, the new accepts that looked wrong are mostly right under this rule: mallet, awl and adze as a "tool with a handle"; axe and scalpel as a "handheld cutting tool". Among labelled items:
  - new accepts are now 3 wrong / 2 right / 5 ambiguous (before: 6 / 1 / 3);
  - new rejects are 12 right / 8 wrong / 14 ambiguous (before: 12 / 5 / 17). The extra wrong ones are v3 applying the exclusion notes.

## 3. A judge that sees only the question (v4): a negative result

**What v4 is:** the same decomposed judge as v3, with the same prompt and the senses, but with requirements taken from the question text only.
- Narrow questions: the phrase split into parts.
- Broad questions: just "It is a *noun*".
- No leaf definition and no exclusion note anywhere.
- F2 v4 adds the Qwen-thinking tie-break on disagreements, as before.

It was run on dev and OOD only; the test set is kept for the final pipeline. Code: `decomposed4_evidence` in `rarebench/judge_lab.py`. Outputs: `results_v4.jsonl` and `decompositions_v4.jsonl` in `lab-01/` and `lab-03-ood/`.

**Results, new labels** (correct / false-accept rate / recall / unresolved; tokens per item):

| | Dev (weighted) | OOD | Tokens, dev / OOD |
|---|---|---|---|
| Current pipeline | .902 / .139 / .962 / .022 | .948 / .050 / .957 / .026 | 420 / 301 |
| F1 v3 | .875 / .075 / .931 / .071 | .928 / .000 / .957 / .065 | 255 / 251 |
| F1 v4 | .870 / **.168** / .985 / .059 | .941 / .000 / 1.000 / .059 | 143 / 166 |
| F2 v3 | .934 / .087 / .953 / .005 | .967 / .033 / .968 / .000 | 328 / 323 |
| F2 v4 | .918 / **.180** / .985 / .001 | .980 / .050 / 1.000 / .000 | **201 / 224** |

**Paired comparisons** (percentage points, 95% intervals from resampling questions):

| | Dev: false-accept rate | Dev: recall | OOD: recall |
|---|---|---|---|
| F1 v4 − F1 v3 | **+10.0 [+4.1, +17.1]** | **+5.8 [+2.0, +10.7]** | +4.3 [0, +12.0] |
| F2 v4 − F2 v3 | **+10.0 [+4.1, +16.9]** | +3.2 [−0.7, +8.0] | +3.2 [0, +8.5] |
| F2 v4 − current pipeline | +5.3 [−1.5, +12.2] | +2.4 [−1.4, +6.5] | +4.3 [0, +9.7] |

**What happened:**
- On dev, v4 accepts about 10 points more wrong answers, along with more right ones.
- OOD is unchanged in false accepts, because its questions are hand-written and precise, and it gains recall.
- v4 is 40% cheaper than F2 v3: shorter requirement lists and fewer disagreements.

**The 15 new false accepts on dev** are almost all broad questions whose noun is vague on its own:
- **"dish"** (6): bun, popcorn, biscuit, baguette, crumpet, tofu. Wiktionary's "dish" includes "a specific type of prepared food".
- **"machine part"** (5): anchor, hasp, transistor, post, hammerhead.
- **"tool" read as "machine"** (3): combine, harvester, haymaker.
- **"container"** (1): beanbag.
- A few high-weight broad items drive the weighted rate (crumpet alone carries 115 of 425).

**The lesson: the leaf definition did two jobs.**
- **Partition** ("tableware belongs elsewhere"): your rule rightly removes this.
- **Clarification:** it pinned down what a vague noun means ("a named prepared savory dish such as a stew"). Without it, the judges take the loosest dictionary reading.

**So "no notes" works only with nouns that are precise on their own.** That is the same generation fix as drift, seen from the other side: a broad question noun must say exactly what it means. "dish" needs a precise noun, and "machine part" needs to say mechanical. The judge cannot be expected to guess the intended reading.

**What I did not do:** I didn't add a "read the question's words in their everyday sense" instruction to the judge, although that is the obvious next mutation. It would be tuned on exactly these 15 dev items, and OOD has too few vague-noun questions to check it. Fixing the nouns is the cleaner route.

## 4. Draft prompt changes, and one run of the draft critic

**The drafts** (in `prompts/`, not wired in). Both state general rules; the examples avoid pilot and OOD questions.
- **`propose_questions_v2.txt`:**
  - gets the leaf's `question_noun`;
  - is told players see only the question;
  - rules: self-contained (keep the category noun, never a broader word), no notes, a defining property, a property that narrows the category, plus the existing rules.
- **`critic_v3.txt`:**
  - sees the question, its requirement list, the leaf, the definition and the exclusions;
  - first lists up to 5 words a fair quiz master would accept but that fall outside the category;
  - then judges the existing four criteria plus three new ones: `self_contained`, `defining` and `faithful`.

**Code changes to wire them in:**
- pass `question_noun` to the proposer;
- build each question's requirement list (v4) before the critic, and store it on the question;
- add the new critic fields to the critic schema and to `CRITIC_CRITERIA`;
- set a combination rule per criterion (see below).

**One run of the draft critic, not tuned afterwards:** all 341 pilot questions plus the 26 OOD questions, both models, compared with my manual classification (section 1). File: `data/experiments/spec-contract/critic_v3_draft.jsonl`; script `scripts/lab/run_critic_draft.py`.

| Check | Flags clear cases | Flags marginal cases | Flags questions I classed clean |
|---|---|---|---|
| `self_contained`, Qwen | 24 of 34 (71%) | 12 of 30 | 19 of 303 (6%) |
| `self_contained`, Gemma | 33 of 34 | 26 of 30 | 108 of 303 (36%) |
| `defining`, either model | **1 of 14** | 1 of 25 | 5 of 129 |

- **Qwen's drift check works.** 13 of its 19 "false" flags are "machine part" questions (chip, capacitor, sensor), the same vague noun v4 failed on. I had missed it, so Qwen was right and my classification wrong. Another is "instrument used to inject fluid" (pipette, baster), which drops "medical". I left my classification file as it was and note the misses here.
- **Gemma's drift check doesn't work.** It lists words that don't answer the question (newt for "semi-aquatic reptile", frog for "reptile", spider for "insect"). Under the current both-must-keep rule it would reject 43% of all questions.
- **Gemma uses `faithful` as a second drift flag** (44 flags, Qwen 3), with sensible reasons ("dish" admits desserts; "fastener" admits glue). The requirement lists themselves are simple, so `faithful` adds little as designed.
- **The `defining` check fails** (1 of 14). Contingent properties ("digital measuring device", "wooden cooking utensil") pass both models. That leaves the proposer rule as the only defence, and it is untested.

**Proposed combination rule** (structural, from this one run, to be validated on fresh questions):
- keep the four current criteria with both models;
- reject on `self_contained` when Qwen flags it;
- drop `defining` and `faithful` from the critic until a version is shown to work on fresh questions.

## 5. Rewrite all questions and rerun? Yes: regenerate, in this order

You agreed to this order on 2026-12-09.

1. **Taxonomy v0.3: fix the nouns.** Proposals are in `taxonomy/taxonomy_v0.3_proposals.md`:
   - 8 clear changes (e.g. container, machine part, dish, metal);
   - 10 marginal ones;
   - 7 "unless allowed" notes dropped;
   - 2 open decisions (two readings; age/sex terms).
   Broad questions are 57% of the pilot and inherit their nouns, so this is the highest-leverage step.
2. **Wire in proposer v2, critic v3 (with the combination rule above) and judge v4 with the Qwen tie-break,** with tests.
   - Fallback if v4 is lenient on the new questions: v3 without the partition notes.
3. **Validate on fresh questions, not the dev set:**
   - **Questions only:** generate for the 3 pilot domains plus 2–3 unseen domains (about 30 GPU minutes), and classify drift, vagueness and contingent properties without seeing judge outputs. Target: no clear drift, without losing too many questions.
   - **Judge:** answers for a sample of those questions; about 150 items labelled blind; v4 against v3. The adoption rule is written down before scoring.
4. **Regenerate the 3 pilot domains end to end** (about 3 GPU hours) and compare with v1. Then the other 9 domains, about 12–18 GPU hours, after the held-out domains are chosen.
   - Keep v1 read-only as the judge dev set.
   - Patching was rejected: the meaning of the questions changes at every stage, every answer would need re-judging anyway, and one pipeline version keeps the provenance clean.

## 6. Dry run of the new generator (step 3a): questions only, 2026-12-09

**Setup:**
- Taxonomy v0.3, proposer v2, requirement lists, critic v3.
- Domains: the 3 pilot domains plus Earth and Occupations, which have never been built. 644 candidate questions.
- Run `data/runs/dryq-v0.3`.
- I classified all 346 narrow questions before reading the critic's verdicts (`spec-contract/dryq_classification.jsonl`, script `scripts/lab/classify_dryq.py`).

| Narrow questions | Clear drift | Clear contingent property |
|---|---|---|
| v1 pilot (after critic v2) | 19 of 147 (12.9%) | 14 of 147 (9.5%) |
| New, pilot domains, before the critic | 1 of 212 (0.5%) | 12 of 212 (5.7%) |
| New, Earth and Occupations, before the critic | 2 of 134 (1.5%) | 0 of 134 |

**Proposer v2 fixes narrow-question drift.**
- The critic rejected all 3 remaining clear cases: "sculpted rock", "optical instrument for magnification" and "person who hunts game for a living".
- Contingent properties fell by about 40% but are not gone ("metal cooking utensil", "insect with wings", "dried spice"). The critic can't see them, so the judge and the gates are the remaining defence: contingent questions lose most of their answers and fail the gates, as "digital measuring device" did in the re-judge.
- One broken question got through the critic: "Name a choreographer" asks for a person. It will fail the gates.

**Critic v3 problems found, fixed in code:**
- **23 of 644 Qwen reviews hit the token limit.** Qwen deliberated inside a JSON string, and each truncated review counted as a rejection. Fix: string length caps in the schema and 1200 tokens. Rerun on those 23: 22 now parse.
- **Qwen's drift flag is reliable on narrow questions but not broad ones:**
  - narrow: 19 of 23 clear cases caught across both sets, with 3.5–3.8% flags on clean questions;
  - broad: 8.6–10.5% flags on clean questions, clustered by leaf. All 14 broad mechanical-part questions were lost, because Qwen treats the definition's examples as exhaustive (axle and gear called "outside").
  - Fix: the drift flag now counts for narrow questions only. Broad-question drift is a property of the leaf noun, decided once in the taxonomy. With this rule the dry run keeps 535 of 644 questions, against 510.
- **Gemma still rejects on specialist vocabulary** (psittacine, calcareous, viticulture, which is fair) and on some noise ("fish starting with C" because of cuttlefish). This is unchanged from critic v2.

**Leaf audit and taxonomy amendment:** see `taxonomy/taxonomy_v0.3_proposals.md` § "Amendment v0.3.1".
- "rock" becomes "type of rock".
- Two bugs of mine in v0.3 are fixed: definitions that still excluded dwellings and poems.
- Three sibling overlaps become overlap groups.

## 7. Judge check on fresh questions (step 3b): adopt rubric v4

**Setup:**
- 60 questions from the dry run (12 per domain, half broad, half narrow; taxonomy v0.3.1), with explorer, inventory and control answers: 2,296 items, 116 of them controls.
- Every item judged by F2-v4 (production rubric v4) and by F2-v3, the fallback.
- **Fixed in `judge-check-v4/config.json` before any verdict existed:** the sample (80 items where the two disagree, 35 agreed accepts, 35 agreed rejects), labels blind to all verdicts, and the adoption rule (F2-v4 if its false-accept rate is at most F2-v3's + 3 pp and its recall at least F2-v3's − 3 pp).
- The two decided 7.1% of non-control items differently.

| Weighted, 120 clear labels | False-accept rate | Recall | Correct | Unresolved | Tokens per item |
|---|---|---|---|---|---|
| F2 v3 | .021 | .975 | .962 | .020 | 323 |
| **F2 v4** | .037 | .987 | .974 | .003 | **197** |

**Result:**
- F2 v4 − F2 v3: false accepts +1.6 pp [−1.0, +4.7], recall +1.2 pp [−0.2, +3.2].
- **The rule says adopt v4.** It used point estimates, as fixed in advance; the upper end of the false-accept interval (+4.7) is above the 3 pp margin.
- **On the 58 clearly labelled disagreements,** the labels side with v4 in 33 and with v3 in 21.
- **Controls:** neither accepts any of the 116.

**The thesis held.** With the new generator's nouns, v4's leniency mostly disappears: on dev, with the v0.2 nouns, v4's false-accept rate was .180.

**The remaining v4 errors cluster on one noun.**
- 7 of its 14 false accepts are bodies of water accepted as a "landform": river, lagoon, tarn, runnel, geyser, plus meadow and relict. v3 sees the leaf's "Bodies of water" note; v4 doesn't.
- My labels say no, but that is debatable. National Geographic's definition of landforms includes bays and seas. Either decide that water bodies count, or narrow the noun. I did not relabel after seeing the results.
- The other v4 false accepts include beverage for "drink" and birdie for "bird", where the answer just names the category; hotdog as a "bread roll"; and pyrostat and copyholder as mechanical parts.

**v3's errors:**
- false rejects: reef, archipelago and rille as landforms; bolt, key and bracket as mechanical parts; watermelon as a melon; quokka as nocturnal;
- false accepts: monastic, fishmonger, mandoline and tundra.

Files: `data/experiments/judge-check-v4/` (scripts `build_judge_check.py`, `sample_judge_check_labels.py`).

## Decisions

**1. Two readings (yours, 2026-12-09): either reading counts, with nothing further specified.**
- The fruit/vegetable, herb and mineral notes are simply dropped.
- Watch item for the fresh-question validation: a rare technical reading of the category word, such as botanical "herb" meaning any non-woody plant, would admit far more answers. If the judges start accepting tulip as a herb, the herb noun needs fixing; the judge rule doesn't.

**2. Age/sex terms (yours to delegate; my decision): they count.**
- Excluding them is not one rule but an instance of "a kind, not a state". That reaches across every domain: age (calf), sex (vixen), life stage (tadpole, sapling), role (pet, poler) and career stage (apprentice, intern).
- The boundary is fuzzy: is a caterpillar an insect, or a puppy a mammal? Such a rule would have to be shown to players and applied consistently by judges, which brings back the inconsistent hidden-rule judging this spec removes.
- Counting them is just the plain reading, so nothing needs specifying or building. v4 already accepts tomcat, bull, tigress, oxen and bullock on dev without any prompt change.
- Rare ones (leveret, cygnet, eyas) are real vocabulary of the kind this benchmark should reward.
- **The part that does generalize is cheap derived forms** (lioness from lion, piglet from pig), which gain rarity at little cost in knowledge. That is a scoring question, related to the variant-name rule and the same in every domain. Measure how often it happens in the regenerated data before adding any rule.

**Still needed from you:**
1. **Taxonomy v0.3:** sign off the clear changes; decide the marginal ones (`taxonomy/taxonomy_v0.3_proposals.md`).
2. Still open from the harness report: the variant-name fix, the held-out domains, and who verifies a sample of my labels.

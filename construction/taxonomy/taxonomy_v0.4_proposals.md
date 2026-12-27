# Taxonomy v0.4: six new domains, for your review

**Status: approved by the owner 2026-12-10:** all six domains, COM.BKP kept, weapons stay out. `taxonomy_v0.4.json` is v0.3.1 unchanged plus the six domains below. Build: runs `v3-<DOMAIN>`.

**Goal:** more breadth of domain, not depth. With 18 domains, five can be held out for the unseen-domain test, which shrinks its uncertainty from about ±3.2 to ±2.0 points (LAB_LOG, 2026-12-10).

**How the domains were chosen:**
- I measured what English offers: WordNet nouns attested by Wiktionary as lowercase one-word common nouns. About 31,000 are usable and 10,000 are already in our leaves.
- Most of the uncovered rest is abstract (attitudes, emotions, evaluative words for people), where membership is opinion. I left that out.
- I drafted 79 concrete leaf ideas in 14 candidate domains, kept those with enough answers and little overlap, and regrouped them into six domains.
- **Weapons and military are left out,** because in v0.2 you replaced the weapons leaf. Say if you want them back; they'd be a seventh domain.

**Predicting yield.** On the 96 existing leaves, the number of usable WordNet words predicts how many questions a leaf yields (rank correlation 0.9). The median by size is: under 40 words, 3 questions; 40–59, 7; 60–99, 10; 100–199, 13; 200 or more, 19. The "pred" column below uses that, capped at the 15-question merge quota.

**Reading the tables:**
- **usable:** inventory words attested as common nouns with a frequency; rare means Zipf ≤ 2.5.
- **overlap:** share of the leaf's words that also appear in another domain's leaves, with the two most-shared domains.
- Inventories are candidate pools from WordNet and include polysemy noise, such as "planet" under followers. The judges and gates filter that; it doesn't reach the dataset.

## The six domains

### PPL: People and relationships (predicted 83)

| Leaf | Question noun | Examples | usable (rare / common) | overlap | pred |
|---|---|---|---|---|---|
| PPL.FAM | family member | niece, stepson, grandaunt | 156 (44 / 112) | 9% OCC, SCI | 13 |
| PPL.PRT | romantic partner | spouse, fiance, paramour | 75 (29 / 46) | 3% | 10 |
| PPL.NOB | royal or noble title | duke, margrave, tsarina | 63 (21 / 42) | 8% | 10 |
| PPL.YNG | child or young person | toddler, adolescent, urchin | 54 (24 / 30) | 22% OCC, ANI | 7 |
| PPL.RES | resident or inhabitant | villager, islander, tenant | 71 (38 / 33) | 17% OCC | 10 |
| PPL.TRV | traveler | pilgrim, hitchhiker, voyager | 190 (78 / 112) | 18% OCC, BLT | 13 |
| PPL.CMP | friend or companion | comrade, crony, sidekick | 79 (27 / 52) | 15% OCC | 10 |
| PPL.FOL | follower or supporter | disciple, devotee, partisan | 83 (39 / 44) | 16% OCC | 10 |

`overlap_group` family_partners: PPL.FAM with PPL.PRT (spouse, bride).

### MED: Medicine and health (predicted 70)

| Leaf | Question noun | Examples | usable | overlap | pred |
|---|---|---|---|---|---|
| MED.PRC | medical procedure | appendectomy, biopsy, dialysis | 101 (81 / 20) | 2% | 13 |
| MED.THR | type of therapy | physiotherapy, chemotherapy | 28 (9 / 19) | 18% | 3 |
| MED.MDC | medication | aspirin, insulin, antibiotic | 352 (274 / 78) | 8% SCI | 15 |
| MED.SYM | symptom | fever, nausea, vertigo | 307 (200 / 107) | 7% SCI | 15 |
| MED.INJ | injury | fracture, sprain, concussion | 57 (19 / 38) | 28% SPT, SCI | 7 |
| MED.FLU | bodily fluid | bile, lymph, saliva | 55 (16 / 39) | 16% | 7 |
| MED.HOR | hormone | insulin, cortisol, oxytocin | 66 (48 / 18) | 15% SCI | 10 |

**Neighbour of Science (SCI).** Read plainly, "disease or medical condition", "chemical compound" and "part of the human body" share answers with symptoms, medications and hormones. Hold out MED and SCI together or not at all. A phobias leaf was dropped: SCI already covers all of them.

### SOC: Commerce, law and crime (predicted 73)

| Leaf | Question noun | Examples | usable | overlap | pred |
|---|---|---|---|---|---|
| SOC.PAY | payment, fee or tax | tariff, tithe, ransom | 119 (33 / 86) | 9% | 13 |
| SOC.SHP | type of shop or market | bakery, haberdashery, souk | 41 (16 / 25) | 27% BLT, HOU | 7 |
| SOC.MER | seller or merchant | grocer, fishmonger, pedlar | 48 (25 / 23) | 15% OCC | 7 |
| SOC.BIZ | type of business organization | corporation, cooperative, cartel | 59 (9 / 50) | 29% | 7 |
| SOC.CRM | crime | arson, perjury, embezzlement | 89 (22 / 67) | 10% | 10 |
| SOC.CRI | type of criminal | burglar, poacher, forger | 130 (64 / 66) | 15% | 13 |
| SOC.DOC | legal document | contract, subpoena, affidavit | 130 (22 / 108) | 22% | 13 |
| SOC.PUN | punishment | flogging, exile, probation | 33 (5 / 28) | 21% | 3 |

Commerce and law were separate candidates, but each was too thin alone. Dropped for size or overlap: financial assets (5 usable), loans and debts (1), coins (48% overlap with SCI's units), legislatures (9), elections (5), legal proceedings (21), systems of government (25; IDE.DOC covers -cracies).

### IDE: Knowledge, belief and the supernatural (predicted 54)

| Leaf | Question noun | Examples | usable | overlap | pred |
|---|---|---|---|---|---|
| IDE.SCI | branch of science or mathematics | geology, entomology, topology | 235 (126 / 109) | 3% | 15 |
| IDE.SOS | social science | sociology, economics, demography | 31 (14 / 17) | 0% | 3 |
| IDE.DOC | philosophical or political doctrine | stoicism, nihilism, socialism | 139 (62 / 77) | 2% | 13 |
| IDE.MYT | mythical creature | griffin, wyvern, kelpie | 47 (18 / 29) | 21% ANI | 7 |
| IDE.SPR | spirit or supernatural being | poltergeist, banshee, seraph | 87 (26 / 61) | 24% | 10 |
| IDE.RIT | religious rite or ceremony | baptism, exorcism, ordination | 34 (9 / 25) | 29% TIM | 3 |
| IDE.OCC | form of divination or magic | astrology, palmistry, necromancy | 20 (9 / 11) | 0% | 3 |

Overlap groups: `fields` (IDE.SCI, IDE.SOS) and `supernatural` (IDE.MYT, IDE.SPR). A "humanities subject" leaf was dropped: 35% of it is Arts vocabulary. Adherents ("atheist", "pacifist") were dropped: only 7 usable.

### COM: Communication and expression (predicted 67)

| Leaf | Question noun | Examples | usable | overlap | pred |
|---|---|---|---|---|---|
| COM.PUN | punctuation mark or typographic symbol | semicolon, ampersand, pilcrow | 62 (20 / 42) | 35% SCI, BLT | 10 |
| COM.PUB | type of publication | gazette, almanac, quarterly | 117 (29 / 88) | 15% | 13 |
| COM.REF | type of reference book | thesaurus, atlas, gazetteer | 32 (7 / 25) | 6% | 3 |
| COM.BKP | part of a book | preface, colophon, flyleaf | **0** | – | 3 |
| COM.MSG | type of letter or message | telegram, memo, epistle | 22 (6 / 16) | 23% | 3 |
| COM.GES | gesture or facial expression | shrug, curtsy, grimace | 48 (14 / 34) | 17% | 7 |
| COM.VOC | sound made with the voice | sigh, giggle, whimper | 113 (34 / 79) | 10% | 13 |
| COM.NOI | noise | thud, clang, creak | 228 (53 / 175) | 18% ART, SCI | 15 |

Overlap groups: `publications` (PUB, REF) and `sounds` (VOC, NOI). **COM.BKP has no WordNet class,** so its inventory is empty: no letter questions, only the basic question and proposed ones, with answers from the explorers alone. Keep it as an experiment or drop it; your call. Dropped: writing implements (10 usable), hairstyles, cosmetics and gaits (14–32 usable, and no domain to group them in).

### TIM: Time, events and occasions (predicted 57)

| Leaf | Question noun | Examples | usable | overlap | pred |
|---|---|---|---|---|---|
| TIM.PER | period of time | fortnight, millennium, aeon | 241 (44 / 197) | 17% SCI, SPT | 15 |
| TIM.DAY | time of day | dawn, dusk, gloaming | 40 (19 / 21) | 12% | 7 |
| TIM.OCC | celebration or social occasion | gala, soiree, wake | 208 (49 / 159) | 21% ART | 15 |
| TIM.CON | competition or contest | regatta, rodeo, triathlon | 49 (10 / 39) | 24% SPT | 7 |
| TIM.MEA | meal | brunch, elevenses, tiffin | 29 (8 / 21) | 28% FOD | 3 |
| TIM.JOU | journey or trip | pilgrimage, safari, odyssey | 40 (7 / 33) | 22% | 7 |
| TIM.ACC | accident or mishap | derailment, pileup, pratfall | 22 (4 / 18) | 27% | 3 |

Overlap group `events` (OCC, CON). TIM.PER shares units of time (hour, minute) with SCI.UNT.

## Decisions for you

1. **The six domains:** approve, or name any to drop.
2. **Weapons and military:** stay out, as in v0.2, or come back as a seventh domain?
3. **Thin leaves**, predicted at 3 questions or fewer: MED.THR, SOC.PUN, IDE.SOS, IDE.RIT, IDE.OCC, COM.REF, COM.BKP, COM.MSG, TIM.MEA, TIM.ACC.
   - In v0.2 you decided thin leaves stay and the gates decide, and I've followed that. They cost little GPU time and don't lower quality per question.
   - The question is whether to drop COM.BKP, which has an empty inventory.
4. **Near neighbours for the unseen-domain split:** MED with SCI. Also, more weakly, SOC.SHP with Buildings, PPL and SOC.MER with Occupations, and TIM.MEA with Food. These matter only when choosing the held-out domains.

## Build and acceptance (written before any build)

- **Build:** each domain as its own run, `v3-<DOMAIN>`, with the current pipeline (critic-keep-v2, gates-v2, rubric v4). About 1 GPU-hour per domain, so about 6 hours: one overnight detached job, which needs your OK.
- **Keep a new domain only if all of these hold:**
  - at least 40 accepted questions after the 15-per-leaf cap (the weakest current domain, Earth, has 48);
  - judges accept at most 1% of the planted wrong-category and invented controls (current: 0.35%);
  - unresolved answers make up at most 1.5% of all candidate answers (current domains: 0.44–1.22%);
  - for PPL, IDE and COM, the most abstract: a blind spot-check of 50 judged answers per domain, labelled before I see the verdicts, with judge false accepts at or below the rubric-v4 judge check (3.7%).
    *Amended by the owner, 2026-12-10, after the IDE and COM results were seen: fail only if false accepts are significantly above 3.7% (one-sided exact binomial, p < 0.05). The same check applies to SOC. See LAB_LOG.*

  A domain that fails is reported as excluded, not patched.
- **Then:** the merge, with held-out domains chosen from all 18.

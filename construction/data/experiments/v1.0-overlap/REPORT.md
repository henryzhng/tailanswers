# Answer overlap in v1.0: audit (2026-12-10)

Numbers: `results.json`, from `scripts/lab/audit_overlap.py` on `data/v1.0`. Nothing in v1.0 has been changed.

**Method.** Questions are compared through their seed answers: accepted, non-control, by canonical form. A held-out question is **flagged** when at least half its seeds appear under a single question in the seen pool. The seen pool is every question in a seen leaf of a seen domain, whatever its split. Seeds are a sample of each category, so shares on questions with 11–15 seeds are rough.

## Findings

**1. Unseen domains are clean.** Of 210 questions, none is flagged. 6.6% of their answers appear anywhere in the seen pool.

**2. Ten unseen-leaf questions (of 190) are near-copies of a seen question.**

| Held-out question | Seeds shared | Rare shared | Seen question (all in train) |
|---|---|---|---|
| meteorological natural disaster (HAZ) | 14/14 | 3/3 | destructive weather phenomenon (WTH) |
| building material that is a type of stone (BLD) | 29/35 | 14/16 | type of rock (ROC) |
| garden tool used for cutting (AGR) | 11/15 | 4/5 | cutting hand tool (HND) |
| aquatic ecosystem (ECO) | 22/34 | 0/2 | body of water (WAT) |
| bed linen made of cotton (BED) | 7/11 | 5/5 | woven cotton fabric (FAB) |
| building material that is a type of wood (BLD) | 24/38 | 2/12 | tree (PLT.TRE) |
| vine that produces edible fruit (VIN) | 14/24 | 4/10 | fruit that grows on a vine (FOD.FRU) |
| garden tool with a long handle (AGR) | 7/14 | 1/2 | hand tool (HND) |
| hand-held garden tool (AGR) | 11/22 | 3/9 | hand tool (HND) |
| measuring instrument for length (MSR) | 6/12 | 2/3 | measuring hand tool (HND) |

**3. There are two causes.**
- **Some held-out leaves are near-subsets of a seen leaf.** Garden tools are mostly hand tools (43% of AGR's seeds are in HND), and natural hazards contain the weather disasters (40% of HAZ's seeds are in WTH). Ecosystems share terms with landforms (desert, delta, estuary, fjord; 32% in LND), and maritime roles share them with trades (shipwright, carpenter, diver; 32% in TRD).
- **A question cuts across into another leaf's category.** Examples: building stone vs rocks, building wood vs trees, and vine fruit vs fruits.

The taxonomy marks only 4 overlap groups, and the merge enforces only the ones that span domains. None of the pairs above is marked.

**4. Re-picking leaves cannot remove generic overlap, only near-subsets.** Any set of held-out leaves inside seen domains shares 21–25% of its answers with the seen pool, against 34% for a typical leaf vs all other leaves. That is inherent to the unseen-leaf design; the unseen-domain split is the clean test.

Grouping leaf pairs that share a given fraction of their seeds can still remove the near-subset leaves. Grouped leaves are held out together or not at all, as the merge already does for the taxonomy's own groups:

| Leaf selection | Held-out leaves | Questions | Flagged | Answer overlap |
|---|---|---|---|---|
| As built | 22 | 190 | 10 | 25% |
| Groups at ≥40% | 21 | 180 | 6 | 24% |
| Groups at ≥30% | 21 | 192 | 5 | 23% |
| Groups at ≥25% | 22 | 189 | 3 | 21% |

At ≥25%, weather and hazards are held out together, and so are metals and alloys. Garden tools, ecosystems, maritime roles and building materials are no longer held out. BLT and ART keep one held-out leaf each instead of two. Three questions stay flagged: cotton bed linen, vine fruit and length measuring.

**5. Duplicates.**
- **One exact duplicate:** "Name a gemstone." It appears once as the gemstone leaf's own question (`MAT.GEM.category.p0`) and once as a sub-category question under minerals (`MAT.MIN.category.gemstone.p0`). Both are in train. They were explored separately, so their seeds overlap only 60%.
- **26 near-duplicate pairs** (seed Jaccard ≥ 0.5), for example aromatic herb / culinary herb and woven cotton fabric / cotton fabric.
  - 20 pairs are within one leaf. That is redundancy, which double-weights a category, not leakage.
  - 3 pairs are flagged questions from finding 2, and 1 is the gemstone duplicate.
  - 2 pairs cross leaves inside the seen splits: natural coastal feature / coastal landform (both train), and sweet baked good (test_seen) / baked dessert (dev).

**6. Side finding: wrong canonical forms.** Canonicalization takes Wiktionary's "inflected form of" link even when the word has its own noun senses. Examples:
- sheet → shit (7 accepted labels)
- beach → bitch (5)
- circle → words (4)
- sheep → shoop, pen → pan, opera → opus (2 each)
- habit → a gloss fragment (2)

Verdicts are unaffected. The scorer, though, checks letter constraints on the canonical form too, so "circle" for a shape starting with C would be rejected; distinct-answer counts are also off. The mapping is consistent, so it does not change the overlap numbers above.

## Proposed cleanup (not applied)

1. Derive leaf overlap groups from the seeds at ≥25%, merge them with the taxonomy's groups, and re-pick the held-out leaves. All splits reshuffle; no split has been read.
2. Move any held-out question still flagged to reserve, with the reason recorded. At ≥25% that means 3 questions, leaving 186.
3. Drop the minerals copy of "Name a gemstone"; the gemstone leaf keeps its own.
4. Record the thresholds and audit results in the split manifest, and re-run this audit on the rebuilt release.
5. Handle the canonical-form fix separately. It is a scorer change: use the word itself when it has its own noun senses.

The thresholds (25% for leaf groups, 50% for flagged questions) are judgement calls, chosen from the tables above.

## Decision (owner, 2026-12-10) and follow-up

- **Leaf grouping and moving near-copies to reserve: not done.** The flagged questions stay where they are and are reported as a known limitation.
- **The minerals copy of "Name a gemstone": dropped** (`data/runs/v1_merge_inputs.json`).
- **Canonical forms: fixed** (canonical-v2), together with the same defect in the frequency rule (freq-v3). Wiktionary "form of" links are now followed only for words WordNet lacks, or as plain singular/plural pairs. A plain plural with no meaning of its own still maps to its singular, so "shoes" cannot satisfy "ending in S", while darts and mumps stay as they are.
  - Over the 16 merge runs: 903 of 78,678 answers changed canonical form and 169 changed frequency.
  - 91 answers that the old forms had blocked were judged: 55 accepted, 35 rejected (including all 12 controls), 1 unresolved.
  - Re-gating added 6 questions and lost none.
- **Re-audit of the rebuilt v1.0** (`after-canonical-v2/results.json`): no exact duplicates. Unseen domains: 0 of 211 flagged. Unseen leaves: 9 of 191 flagged ("garden tool with a long handle" fell below 50%). The 3 remaining canonical mappings the heuristic flags are correct (lice → louse, ouverture → overture, pastress → pastoress).

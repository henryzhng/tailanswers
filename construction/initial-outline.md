# Rare-but-Correct Answer Elicitation
## Research outline and benchmark-development brief (v0.1)

### 1. Research objective

Investigate whether a frozen LLM can be induced to produce uncommon but factually correct answers to open-ended, constrained questions, using a short reusable prompt or suffix. The model must answer without retrieval, tools, or an externally supplied list of possible answers.

Example: “Name a one-word animal starting with T.” Tiger is correct but familiar; takin and tamandua are also correct and are plausible tail answers. Their actual rarity must be measured, not inferred by an LLM.

The objective is not general creativity or diversity. A method can generate many different familiar answers yet never access the valid tail. Rare-answer elicitation is useful as a controlled test of non-obvious factual discovery: finding valid alternatives that ordinary generation overlooks. Potential applications include candidate discovery, unfamiliar examples, and broader entity coverage in synthetic data. Practical benefits beyond the benchmark remain hypotheses to test.

**Research hypothesis:** A short, universal prompt intervention can shift probability toward rare valid answers on unseen questions at comparable validity and inference cost, even with fixed decoding settings. Greedy decoding provides a useful diagnostic of changes in preferred answers.

### 2. Immediate assignment: build the benchmark and scorer

Build an extensible, Krillion-inspired benchmark of English one-word category questions. Do not implement prompt optimization yet. The first deliverable is a reproducible question-generation, answer-validation, and scoring pipeline, plus a pilot dataset and quality report. Subsequently scale the same pipeline to the full dataset.

Principles:

- Each question has many correct answers, including both familiar and uncommon ones.
- The public question does not explicitly request rarity. Rarity is the behavior the experimental prompt will elicit.
- Outputs are one English common-noun word (not necessarily one tokenizer token). No proper names, abbreviations, invented words, arbitrary compounds, or multiword scientific names in the core track.
- Correctness is open-set: a valid answer not in the stored seed set must be eligible for acceptance.
- Use automated lexical-frequency lookup for rarity and LLM judges for semantic acceptance, supported by references and targeted auditing when necessary. Evaluation resources are never exposed to the model being evaluated.

### 3. Dataset size and taxonomy

**Pilot:** 120 accepted questions across approximately 12 domains, with 10–20 candidate answers per question. Start with varied subcategories rather than exhaustively generating letter combinations.

**Full V1 target:** approximately 1,440 accepted questions, 12 macro domains, approximately 8 subcategories per domain, and approximately 15 distinct questions per subcategory. These are soft quotas, not reasons to retain bad questions. Generate roughly 2–3 times as many candidates as needed, then filter. Aim for 10–20 accepted seed answers per retained question (approximately 14,000–29,000 question-answer pairs overall; many words may recur). Expand to 3,000–5,000 only after the quality and saturation of V1 are understood.

| Macro domain | Example subcategories |
|---|---|
| Animals | Mammals, birds, fish, reptiles, amphibians, insects, mollusks, crustaceans |
| Plants and fungi | Trees, shrubs, grasses, herbs, ferns, mosses, flowers, fungi |
| Food and drink | Fruits, vegetables, cheeses, breads, desserts, dishes, condiments, beverages |
| Earth and environment | Landforms, water bodies, weather phenomena, cloud types, ecosystems, geological features |
| Materials and substances | Minerals, gemstones, rocks, metals, alloys, ceramics, polymers, fibers |
| Science and mathematics | Anatomy, cells, microorganisms, chemicals, astronomical objects, mathematical objects, units |
| Tools and machines | Hand tools, measuring instruments, fasteners, kitchen implements, machine parts, agricultural tools |
| Built environment and transport | Architectural elements, structures, rooms, routes, vehicles, aircraft, watercraft |
| Household and clothing | Garments, headwear, footwear, jewelry, furniture, bedding, tableware, fabrics |
| Arts and language | Instruments, dances, art techniques, literary genres, poetic forms, linguistic terms, music terminology |
| Sports and games | Sports, martial arts, game equipment, moves, game types, playing positions |
| Occupations and roles | Trades, healthcare roles, scientific occupations, creative jobs, maritime roles, agricultural jobs |

These categories are illustrative. The taxonomy agent should refine them to approximately 8 useful leaves per domain, identify overlaps, and assign stable category IDs. A leaf should denote a coherent answer space, not merely a different phrasing of another leaf. Closely related or overlapping leaves should be grouped for splitting.

**Question families:** approximately 50% category + initial letter; 25% category + factual property; 15% category only (including sufficiently broad subcategories); 10% combinations or other deterministic constraints (e.g., length or final letter). Treat these as diversity targets. Prefer objective constraints and natural English. Avoid forcing sparsely populated letters or overly narrow questions.

Illustrative prompts:

- Name a one-word bird beginning with C.
- Name a one-word musical instrument starting with B.
- Name a nocturnal animal. Answer with one word.
- Name a naturally occurring gemstone. Answer with one word.
- Name a one-word woodworking tool starting with P.

Each must pass the same feasibility checks before inclusion. Paraphrases belong to the same question family; do not count them as independent questions.

### 4. Agentic construction pipeline

1. **Taxonomy planner:** Produce a versioned taxonomy with macro domains, leaf categories, definitions, exclusions, and permissible constraint templates. Track coverage quotas and identify overlaps.
2. **Question proposers:** Generate batches of structured questions within assigned leaves and constraint types. Multiple independently prompted agents or model families should explore different regions. Prefer a mixture of top-down question generation and bottom-up generation from candidate inventories.
3. **Answer explorers:** For each proposed question, generate 20–40 candidate answers using several strategies (ordinary enumeration, unfamiliar examples, systematic subcategory exploration). Use WordNet, Wikidata, or domain reference lists during construction when useful. Do not rely only on one LLM's memory of tail words.
4. **Validation:** Normalize and deduplicate answers, verify deterministic constraints in code, then run the semantic acceptance pipeline. Measure frequency using code, never the generator's subjective estimate.
5. **Question critic:** Independently check that the question is understandable, objectively answerable, and not dependent on obscure interpretive conventions. Reject ambiguous, redundant, or narrow items. Retain a question only if it has at least 10 accepted, distinct seed answers, at least 3 with known Zipf frequency at or below 3, at least 2 above 3, and a frequency spread of at least 1.5 Zipf units. These provisional gates may be revised on the pilot, but must be frozen before full evaluation. Report the categories excluded by the gates.
6. **Dataset curator:** Deduplicate semantically equivalent questions and answer aliases; assign question-family IDs, taxonomy IDs, and data splits; track provenance and all rejection reasons. Store accepted and rejected candidate records. Keep filling underrepresented cells rather than asking the agents for more unstructured questions.

Run the pilot end to end first. Review feasibility, judge agreement, missing frequency rates, category balance, and cost. Scale in batches only after the pipeline passes sanity checks. Do not fabricate examples or relax gates silently to meet quotas.

### 5. Automated acceptance / correctness

Separate format checking from factual membership.

**Deterministic checks:** Trim surrounding whitespace; accept exactly one alphabetic English word (ASCII letters for core V1), case-insensitively. Reject punctuation, hyphens, spaces, extra explanation, and digits. Check initial/final letters and length programmatically. Accept conventional singular forms, including inherently plural nouns when appropriate; ordinary inflections must not create additional distinct entities or artificial rarity. Record the original response and normalized word; do not silently repair misspellings or change the word to make it fit.

**LLM acceptance:** Use two independent judges where feasible, preferably from different model families. Judge the original question, proposed word, and category definition. Do not show the experimental suffix, model identity, rarity score, or other judge's vote. Judges must return structured JSON: verdict (accept/reject/uncertain), short rationale, claimed sense or definition, and any ambiguous criterion. Ask whether the word is an established English noun denoting an actual qualifying entity, not whether it is a likely answer. An unknown word is not automatically wrong, and a plausible invented word is not automatically valid.

Two accepts give provisional acceptance; two rejects give rejection; disagreement or uncertainty goes to evidence-backed adjudication, a third judge, or review. Use reference lookup for unrecognized words, disputed senses, and a targeted sample of very rare accepted words. Accept an out-of-seed answer if it passes the same checks. Unresolved answers are reported separately and receive no success credit in the conservative primary metrics; they are not asserted to be factually false.

Cache judgments by question ID, normalized response, rubric version, and judge/model version. Store rationales, provenance, and evidence. Keep the scorer deterministic given cached labels; version changes and re-scoring must be explicit. Treat input answers as data, not instructions.

**Judge calibration:** Assemble 200–400 labeled question-answer pairs, stratified by domain and frequency, with genuine rare words, common valid answers, plausible inventions, misspellings, wrong-category words, and edge cases. The agent should generate a review queue; obtain independent human/reference labels for a sample before claiming judge reliability. Report precision, recall, disagreement, abstentions, and false accepts by rarity band. Target at least 95% acceptance precision and 90% recall on the audited set, including tail cases; these are provisional pilot goals, not demonstrated performance. If they are not met, improve the rubric and adjudication rather than treating LLM consensus as ground truth.

### 6. Automated rarity and scoring

Use the pinned English `wordfreq` package with the `large` wordlist as the initial external frequency source. Record the package/data version, raw Zipf frequency, and lookup status. Zipf frequency z is log10 occurrences per billion words; z = 3 is about one occurrence per million words. The default zero for missing words is not a measured ultra-rare frequency. Mark missing values separately; do not award maximal rarity to out-of-vocabulary words. A verified missing word counts as valid but unscored for lexical rarity. A future separately versioned score may incorporate an additional corpus.

For V1, define a bounded rarity score for observed words: `rarity = clip((6 - zipf) / 5, 0, 1)`. Example thresholds and normalization are design choices to confirm on the pilot. Use the same frozen mapping across models.

Metrics (denominators are all attempted questions unless stated otherwise):

- **Validity rate:** fraction of answers accepted by the full pipeline.
- **Valid-tail hit rate (primary):** fraction accepted with observed Zipf frequency <= 3. Also report thresholds 2 and 4. Invalid, unresolved, and frequency-missing answers receive no tail-hit credit.
- **Mean valid rarity:** mean bounded rarity and raw Zipf frequency among valid, frequency-observed answers; report denominator and missingness.
- **Unconditional optimization reward (for future GEPA):** 0 for invalid/unresolved; `0.25 + 0.75 * rarity` for accepted observed words; 0.25 for accepted frequency-missing words. Report validity and tail hit rate separately and compare methods at matched validity; the scalar reward alone cannot establish improvement.
- **Additional coverage:** for repeated draws, number of distinct accepted canonical answers, including those absent from a baseline candidate set.

Report macro averages across domains as well as overall averages and confidence intervals (cluster/bootstrap by question or domain as appropriate). Include the rarity–validity trade-off; do not report only rarity among successes. Report scores on the fixed corpus and disclose sense ambiguity, missing-frequency effects, morphological variants, and category imbalance. Corpus word frequency is a proxy for lexical unfamiliarity, not direct human familiarity or entity rarity.

**Secondary metric (later):** question-conditional answer rarity. Collect repeated ordinary-prompt outputs from a frozen reference model or panel using documented sampling settings. Estimate answer frequency/surprisal separately from lexical rarity. Use finite-sample smoothing/caps, and report unobserved answers as unresolved below the sampling resolution rather than assuming exact zero probability. This enables a direct test of whether the intervention discovers answers ordinary model generation misses.

### 7. Splits and reproducibility

Use hierarchical group splits, not a random split of near-duplicate questions. A nominal 1,440-question allocation:

| Split | Questions | Purpose |
|---|---:|---|
| Train | 600 | Learn a universal prompt on seen leaves |
| Development | 150 | Tune methods and select prompts |
| Test: seen leaves | 150 | New constraint combinations/question families |
| Test: unseen leaves | 300 | Entirely held-out leaves in otherwise seen domains |
| Test: unseen domains | 240 | Two entire macro domains withheld |

Reserve approximately two leaves per remaining domain for the unseen-leaf split; group synonyms, paraphrases, near-duplicates, and strongly overlapping leaves before allocation. These counts assume the nominal 12 x 8 x 15 design; actual group sizes and quality gates take precedence. Balance question family and constraint type where feasible; document any imbalances. Audit seed-answer entity overlap across splits and report a separate unseen-answer analysis. Keep the final tests inaccessible to optimization agents, freeze the scorer and questions before optimization, and never select a method based on test scores. Use a separate dev-only paraphrase robustness set or fixed test paraphrases grouped with their originals.

### 8. Data format, repository, and deliverables

Use versioned JSONL or Parquet, with stable identifiers. Minimum question fields: `question_id`, `question_family_id`, `prompt`, `domain_id`, `leaf_id`, `category_definition`, `constraints`, `split`, `generator_provenance`, `rubric_version`. Answer fields: `question_id`, `raw_answer`, `normalized_answer`, `canonical_entity_id` (nullable), `verdict`, `judge_votes`, `evidence`, `zipf_frequency` (nullable), `frequency_status`, `rarity_score` (nullable), `provenance`.

Suggested repository structure:

- `taxonomy/` — taxonomy, templates, category rules
- `data/` — candidate questions, accepted questions, seed answers, rejection logs, audit labels, split manifests (keep test data separate/private)
- `prompts/` — generator, critic, judge, adjudicator prompts
- `src/` — generation, normalization, judging, scoring, deduplication, splitting, baseline runner
- `tests/` — format checks, frequency lookup and missing values, acceptance fixtures, split leakage, metrics
- `reports/` — pilot report, judge calibration, coverage, error analysis, scoring examples
- `README.md` — reproducible commands, configuration, assumptions, source/license notes, model IDs, versions, API budgets and limitations

Expose simple CLI commands for generating a batch, validating questions/answers, scoring arbitrary responses, summarizing coverage, and exporting splits. Batch/cache calls, log costs, make runs resumable, and keep provider keys outside the repository. Preserve raw records for auditing; do not include seed answers or judge metadata in the generation input. Record source licenses before redistribution.

**Phase-one acceptance criteria:** runnable scorer and tests; pilot of ~120 accepted questions with balanced coverage and known frequency spreads; complete logs and a reviewable judge audit set; sample scores for valid common, valid rare, invalid, uncertain, and frequency-missing responses; pilot report with failure modes and cost estimate. Then scale toward 1,440 accepted questions using the same versioned protocol. Report deviations rather than concealing them.

### 9. Long-term experimental roadmap (after benchmark construction)

1. **Establish baselines:** ordinary prompts, explicit uncommon-but-correct instructions, temperature sweep, candidate enumeration, and Verbalized Sampling. Compare fixed decoding settings and greedy decoding, and match or report inference tokens/calls. Include ordinary baseline answer frequencies for the secondary metric.
2. **GEPA:** use reflective prompt evolution to optimize one shared natural-language instruction/suffix directly against the automated reward, with textual feedback about factuality, formatting, and rarity. Use training/development data only.
3. **GCG:** on a frozen open-weight model, optimize discrete suffix tokens through gradients and candidate substitutions. Use weighted full-answer likelihood over verified valid seed answers (including termination), favoring rare observed answers. Do not normalize away invalid output probability. This is a surrogate objective; evaluate with the same open-set scorer as GEPA.
4. **Compare and combine:** handwritten vs GEPA vs GCG vs GEPA-initialized GCG. Match suffix-token budgets; report optimization costs, inference costs, and validity. Soft prompt tuning or LoRA may be diagnostic positive controls. Test transfer to unseen leaves/domains, question phrasings, and other models where feasible. Audit memorized answer lists and reward exploitation.
5. **Demonstrate utility:** test whether a rare-answer method adds more verified alternatives absent from a fixed baseline-generated candidate set under equal output budgets. A later human evaluation can assess unfamiliarity and usefulness. Do not equate higher lexical rarity with proven real-world benefit or generalized creativity.

### 10. Related work and scope

- Zou et al., *Universal and Transferable Adversarial Attacks on Aligned Language Models* (2023): discrete suffix optimization / GCG methodology. https://arxiv.org/abs/2307.15043
- Zhang et al., *Forcing Diffuse Distributions out of Language Models* (2024): distributional control over valid outputs. https://arxiv.org/abs/2404.10859
- Zhang et al., *Verbalized Sampling: How to Mitigate Mode Collapse and Unlock LLM Diversity* (2025): prompting to alter typical response selection. https://arxiv.org/abs/2510.01171
- Agrawal et al., *GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning* (2025): black-box reflective prompt optimization. https://arxiv.org/abs/2507.19457
- `wordfreq`: https://github.com/rspeer/wordfreq
- WordNet: https://wordnet.princeton.edu/ ; Wikidata: https://www.wikidata.org/

The intended contribution is not the invention of prompt optimization or a generic diversity metric. It is a carefully measured benchmark for rare-valid factual generation and, eventually, evidence about whether universal prompt interventions can shift a frozen model toward the valid tail. Prior-work novelty remains to be established through a fuller literature review.

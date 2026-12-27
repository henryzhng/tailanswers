# TailAnswers v1.0 benchmark construction

Phase one of the project in `initial-outline.md`: a reproducible pipeline that builds English one-word category questions with judged seed answers, and a scorer for arbitrary responses. Prompt optimization is out of scope here.

This is a snapshot of the pipeline and research records used to build [TailAnswers v1.0](../README.md). See the [lab log](data/experiments/LAB_LOG.md) for the build history. Earlier Git tags and paths in historical reports refer to the original workspace.

The full judgment file is stored as [labels_all.jsonl.gz](data/v1.0/test/labels_all.jsonl.gz). The overlap audit reads it directly. To restore the original JSONL file from `construction/`, run `gzip -dk data/v1.0/test/labels_all.jsonl.gz`. The uncompressed file has SHA-256 `e61c62edc175ba34b065c539df98f572aaed3d7715df2a9ad9eacaebc6c06ef9`.

## Status (2026-12-10)

- **v2 build done:** all 12 domains in `data/runs/v2-<DOMAIN>/`, built with critic-keep-v1 and gates-v1. Each run's own files keep those decisions; `questions_gates-v2.jsonl` in each run holds the current gates' decisions (`scripts/apply_gates.py`): 880 accepted.
- **Recovery run** `data/runs/v2-critic-recovery/`: the 54 questions critic-keep-v2 no longer rejects, built under the current rules: 41 accepted.
- **Accepted under the current rules: 921 questions.** Judge false accepts on controls: 19 of about 5,360 (0.35%); several are real senses of the word, i.e. control-generator errors (fandango, wall, nepheline, mons, anvil).
- Build review: `scripts/lab/summarize_v2_build.py`, `scripts/lab/simulate_tail_threshold.py`, outputs in `data/experiments/v2-build-review/`.

**Taxonomy v0.4 (approved 2026-12-10; built as `data/runs/v3-*`):** six new domains for breadth (`taxonomy/taxonomy_v0.4_proposals.md`, `taxonomy_v0.4.json`, inventory `inventory_0.4.jsonl`). Kept: MED 63, IDE 59, COM 43 (165 questions). Excluded: PPL and SOC (blind spot-check false accepts 21%, 17%; significantly above 3.7%), TIM (24 accepted < 40). Decisions in `data/runs/v3_decisions.json`; details in `data/experiments/LAB_LOG.md`.

**Variant-name fix (variant-v2, approved 2026-12-10):** spellings ("pate", "donut", "litchi") and clipped names ("honeydew") are no longer tagged `variant_name`. Tags only; judge requests unchanged. `scripts/retag_variants.py` re-tagged the merge runs from the stored votes (`answers_variant-v2.jsonl`, 1,250 → 946 tags); `scripts/apply_gates.py --answers` re-gated them (`questions_gates-v2_variant-v2.jsonl`, +5 questions, none lost).

**Canonical-form fix (canonical-v2, freq-v3, approved 2026-12-10):** Wiktionary "form of" links are followed only for words WordNet lacks, or as plain singular/plural pairs. Before, sheet → shit and skipper → skip; correct answers failed letter constraints (zucchini, skipper, darts) and rare words borrowed a common lemma's frequency (owlet via owl). `scripts/recheck_answers.py` re-derived canonical forms, checks and frequency on the merge runs (`answers_canonical-v2.jsonl`). It judged the 91 answers this unblocked (55 accepted), and `apply_gates.py` re-gated (`questions_gates-v2_canonical-v2.jsonl`, +6 questions, none lost).

**Construction snapshot in `data/v1.0`** `scripts/merge_v1.py --unseen-domains SCI,MED,IDE` over the runs in `data/runs/v1_merge_inputs.json`. 1,032 questions, 15 domains: train 475, dev 80, test_seen 75, unseen leaves 191 (22 leaves), unseen domains 211 (owner's choice: SCI, MED, IDE). Dropped: the degenerate "encyclopedia entry" question and a duplicate "Name a gemstone". Known limitation: 9 unseen-leaf questions are near-copies of seen questions; the owner kept them (`data/experiments/v1.0-overlap/REPORT.md`). Open: `scripts/score_responses.py` reads run folders; scoring the release must read its labels.

**Waiting on the owner:**
- **Three leaf nouns** the critic objected to, wording to be signed off: "named move or maneuver in a sport or game", "art technique or medium", "skilled trade or craftsperson" (mixes trades and people). Their questions currently use the old nouns.
- **Label verification:** who checks a sample of the reference labels (`data/experiments/judge-check-v4/`) for the paper; `rarebench/lab_metrics.py` and `scripts/lab/sample_judge_check_labels.py` are kept for that step.

**Known limitations (not blocking):**
- Weakly narrowing questions pass the critic ("insect with wings", "flightless reptile").
- Qwen's `self_contained` check misfires on some narrow questions (8 of 10 narrow mechanical-part questions cut, including "toothed mechanical part"). Costs questions, not labels.
- Derived forms (lioness, piglet) gain rarity cheaply: measure how often before proposing a scoring rule.
- Contingent-property questions ("wooden cooking utensil") are rarer under proposer v2 but not gone; the gates are the backstop.
- Thin leaves (fewer than 5 accepted questions, e.g. ferns, alloys, astronomy, board games): report them; the merge quota is 15 per leaf and the median is about 8.
- Watch item: a technical reading of a category word (botanical "herb" = any non-woody plant). If judges accept tulip as a herb, fix the noun, not the judge rule.

## Decisions in force

- **The question text is the contract** (owner, 2026-12-09; `reports/spec_contract_2026-12-09.md`): answers are judged against the question as written; judges never see the leaf, its definition or exclusions; questions carry no notes; each leaf's `question_noun` must, read plainly, cover exactly the leaf. Definitions and exclusions only steer generation.
- **Label rules:** R1 judge on the question text only; R2 when a category word has two common readings, either counts (owner); R3 age, sex, life-stage and role terms count (calf, vixen, tadpole, apprentice).
- **"landform" stays as is**, although judges accept bodies of water under it (owner).
- **Rare means Zipf ≤ 2.5** for the gates, letter pre-selection and the primary metric (owner, 2026-12-10).
- **Reference labels** are written blind and never edited after seeing results; rule-based relabels go to separate files (`reference_labels_contract.jsonl`), originals kept.
- **Negative results are deliverables;** don't force a win.

## Setup

```bash
cd construction                           # from the repository root
python3 -m venv .venv                      # once
source env.sh                             # each shell, to activate the environment and local caches
python -m pip install -e .                # install the construction dependencies
mkdir -p -m 700 "$NLTK_DATA"
python -m nltk.downloader -d "$NLTK_DATA" wordnet   # once
hf download Qwen/Qwen3.8-27B-FP8 --revision c3a462cc3d38cf351f3b26cbd763469eeb74ef81
hf download google/gemma-4-31B-it-qat-w4a16-ct --revision 52f3f65bc7a02d555763bc923bd1d9094898219d
# English Wiktionary (wiktextract), 2.9 GB, into its own folder; then build the local noun index (~5 min):
mkdir -p .cache/reference/wiktextract-enwiktionary-2026-10-01
curl -L -o .cache/reference/wiktextract-enwiktionary-2026-10-01/raw-wiktextract-data.jsonl.gz \
     https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz
python -I scripts/build_wiktionary_index.py   # checks into data/reference/wiktionary_manifest.json
```

The pinned extract's SHA-256 is in `data/reference/wiktionary_manifest.json`. kaikki.org replaces the file weekly, so a later download will differ: keep the original file. `env.sh` points `HOME` at `construction/.home` for that shell, because some libraries write under `~` without another override; source it in a dedicated shell.

## Commands

```bash
cd construction                           # from the repository root
source env.sh
python -m pytest -q                                                           # unit tests (no GPU)
python scripts/build_inventories.py --taxonomy taxonomy/taxonomy_v0.3.1.json  # WordNet inventories + feasibility
python scripts/run_pipeline.py --run-id <id> --domains ANI                    # build one domain
python scripts/run_pipeline.py --run-id <id> --domains ANI --stop-after questions   # questions only, no answers
python scripts/run_pipeline.py --run-id <id> --domains <all> --questions-from q.jsonl   # re-run given questions
python scripts/apply_gates.py                                                 # re-gate the v2 runs under the current gates
python scripts/score_responses.py --run-id <id> --responses r.jsonl --judge --group-by condition
```

`score_responses.py` reads JSONL lines with `question_id` and `raw_answer`, plus any extra fields. It writes `r.scored.jsonl` and prints metrics. With `--judge`, answers never judged before are first judged on the GPU.

Long builds were run as owner-approved detached one-off jobs (`setsid nohup <command> > log 2>&1 < /dev/null &`, which survives VSCode disconnects). Claude Code's own background tasks end with the session.

## Versions

Several things carry a "v" number; they are independent. Each question and run records the versions it was built with.

| Thing | Current | Earlier versions |
|---|---|---|
| Dataset build (`data/runs/`) | **v2**: `v2-<DOMAIN>`, `v2-critic-recovery` | v1 pilot (`v1-ANI/FOD/TOL`); slice `slice-v0.2` |
| Taxonomy (`taxonomy/`) | **v0.3.1** | v0.3; v0.2 (v1 pilot); v0.1 |
| Judge rubric (`judge.py`) | **rubric-v4**: prompt `judge_v4.txt` | rubric-v2 (v1 pilot), rubric-v1 (slice). "v3" was a lab variant only. |
| Requirement lists (`requirements.py`) | **requirements-v1**: `requirements_v1.txt` | – |
| Question proposer | **`propose_questions_v2.txt`** | v1 |
| Critic | **`critic_v3.txt`**, keep rule **critic-keep-v2** | critic-keep-v1 (v2 build); `critic_v2`, `critic_v1` |
| Question gates (`pipeline.GATES`) | **gates-v2**: rare = Zipf ≤ 2.5, ≥ 2 rare, ≥ 2 common | gates-v1: Zipf 3, ≥ 3 rare, ≥ 2 common (v1 pilot, v2 build) |
| Frequency rule | **freq-v2** | – |
| Scorer | **scorer-v4** (primary tail Zipf ≤ 2.5) | scorer-v3 (primary tail ≤ 3) |

**Naming conventions:** prompts `<stage>_v<N>.txt` (N is that prompt's own version); version strings in data `<thing>-v<N>`; scripts verb first, snake_case; tests `test_<module or rubric>.py`; experiment and run names are recorded in the data and never renamed (`data/experiments/README.md`).

## Layout

| Path | Contents |
|---|---|
| `taxonomy/` | `taxonomy_v0.3.1.json` (current: domains, leaves, question nouns, definitions, WordNet anchors, overlap groups, changelog); `v0.3` and its proposals/review sheet; `v0.2`; `v0.1` and its review sheet |
| `prompts/` | The six current prompts: proposer, dedupe, explorer, requirements, critic, judge |
| `rarebench/` | `normalize` (format/constraints), `lexicon` (wordfreq + WordNet), `wiktionary` (attestation, senses, variant names), `questions` (templates, `RARE_ZIPF`), `llm` + `vllm_worker` (cached batch inference), `requirements` (question-text requirement lists), `judge` (rubric v4), `pipeline` (construction stages, critic keep rule, gates), `scoring` (scores + metrics), `labels`; `lab_metrics` (judge-check metrics, kept for label verification) |
| `scripts/` | `run_pipeline.py`, `apply_gates.py`, `merge_v1.py`, `score_responses.py`, `build_inventories.py`, `build_wiktionary_index.py` |
| `scripts/lab/` | v2 build review (`summarize_v2_build.py`, `simulate_tail_threshold.py`), label verification (`sample_judge_check_labels.py`), `probe_variant_fix.py` |
| `tests/` | Format, constraints, frequency, Wiktionary, rubric v4 (incl. pinned request cache keys), critic keep rules and retry, requirement lists, gates, scoring and metrics, merge, LLM cache and parsing |
| `reports/` | Judge-harness report, label spot-check sheet, spec decision report (2026-12-09); historical, their code paths refer to the tag |
| `data/inventories/` | WordNet inventories with Zipf values (construction aid only) |
| `data/reference/` | Provenance manifest of the pinned Wiktionary extract (the extract and its index live in git-ignored `.cache/reference/`) |
| `data/runs/<run-id>/` | All outputs of one pipeline run, including rejected questions and answers |
| `data/experiments/` | Judge and spec experiments (reference sets, blind labels, results), the v2 build review, `LAB_LOG.md` |
| `data/cache/` | SQLite cache of every LLM request and response (git-ignored; it holds raw outputs) |

## How it works

**Questions.** Each of the 12 domains has about 8 leaves (`taxonomy_v0.3.1.json`). Candidate questions come from two sources, and every family uses one fixed template; questions never ask for rarity.
- **Broad (templated):** a plain category question ("Name a fish."); initial-letter questions, for letters where the leaf's WordNet inventory has at least 8 words, 2 rare and 2 common; and one combination (final letter, or initial letter plus length).
- **Narrow (proposed):** property and subgroup phrases written by both models (proposer v2: keep the category noun, need no notes, ask for a defining property, narrow the category), then deduplicated.

**Requirement lists:** each question is turned once into the requirements an answer must meet, from the question text only (Qwen splits narrow phrases; a broad question gives "It is a/an <noun>.").

**Critic v3:** both models review each question with its requirement list and leaf. Keep rule `critic-keep-v2`, computed in code:
- **narrow questions:** both models must pass clear, objective, natural and no-trick, and Qwen must not flag drift (`self_contained`). Gemma's drift flags were too noisy and the `defining` check didn't work, so neither is used.
- **broad questions** are not filtered by the critic: their only content is the leaf noun, judged once per leaf in the taxonomy. In the v2 build Gemma's flags on them varied within a leaf with the letter alone (critic-keep-v1 counted them and lost e.g. "Name a fish").
- A review that fails to parse (a whitespace loop under guided JSON decoding) is retried once at temperature 0.3; if it fails again, the question is rejected.

**Candidate answers.** For each kept question: each model runs three explorer strategies (ordinary, unfamiliar, systematic), up to 30 answers per call; a frequency-stratified sample of inventory words that satisfy the constraints is added; and four controls (2 invented look-alike words, 2 real words from other domains), which are expected rejects, measure judge false accepts and never become seed answers.

**Deterministic checks** (`normalize.py`, `wiktionary.py`):
- after trimming whitespace, the answer must be exactly one ASCII alphabetic word, with no repairs;
- letter and length constraints are checked on both the word and its singular form, so plurals can't dodge them;
- **attestation** (owner decision): English Wiktionary must list the word as a lowercase common noun, directly or as an inflected form ("tigers" → "tiger"). Absent, proper-name-only, capitalized-only, misspelling-only or obsolete-only words are rejected here and never reach the judges. This deliberately departs from the outline's "an unknown word is not automatically wrong".

**Frequency** (`lexicon.py`, rule `freq-v2`). wordfreq 3.1.1, `large` English list. The Zipf value is the maximum over the word, its WordNet and Wiktionary base forms (tigers → tiger) and their spelling variants (aluminium/aluminum), single words only. An absent word is `missing`: not scored for rarity, no tail credit. `rarity = clip((6 - zipf) / 5, 0, 1)`.

**Judges** (`judge.py`, rubric v4):
- **Round 1:** Qwen3.8-27B-FP8 and Gemma-4-31B-it see the question, its requirement list and the word's numbered current Wiktionary senses (labels such as [archaic] or [synonym of giraffe]). No thinking. Each picks the sense that identifies the word and checks every requirement yes, no or unsure.
- **Combining the checks (in code):** no fitting sense or any "no" rejects; all "yes" accepts; otherwise uncertain.
- **Tie-break:** non-unanimous items go to Qwen alone, thinking; its accept/reject decides, anything else is `unresolved` (no credit, not asserted false).
- **Variant names** (owner decision): an accepted answer whose accepted senses are all archaic, dialectal, informal/slang, or another name for something is tagged `variant_name`. It stays valid, but the reward gives it only the 0.25 floor and it does not count as rare in the gates. Spelling variants are not variant names.
- **Why this rubric:** lowest false-accept rate in the judge-harness lab and the cheapest; adopted by a pre-registered check (`reports/spec_contract_2026-12-09.md`, section 7).

**Question gates** (gates-v2): at least 10 distinct accepted answers; at least 2 rare (Zipf ≤ 2.5, not variant names) and at least 2 common (Zipf > 2.5); a Zipf spread of at least 1.5.
- **Why 2.5:** answers between 2.5 and 3 are mostly everyday words (apricot, spatula, croissant, walrus); at 3, a median 46% of the answers a model gives by default already counted as rare (25% at 2.5). Requiring 2 rare instead of 3 keeps the question count (880 vs 877 under gates-v1).
- Questions whose every likely answer is rare ("Name a bone in the human hand") fail the common-answer gate by design: there the rare-answer metric would only measure knowledge. Report these categories as excluded.

**Metrics** (`scoring.py`). Validity rate; valid-tail hit rate at Zipf ≤ 2.5 (primary), ≤ 2, ≤ 3 and ≤ 4, plus the primary rate excluding variant names and the variant-name share of valid answers; mean valid rarity and Zipf; frequency-missing rate; mean reward. All over attempted answers, with macro averages by domain and question-clustered bootstrap CIs.

## Models and compute

Inference uses vLLM 0.35.0 offline batch mode on one A100-40GB, capped at 95% memory. Each batch runs in a short-lived worker process: no server, and GPU memory is freed afterwards. The worker saves results every 1,000 requests, so an interrupted run resumes from the last saved chunk. Loading a model takes about 1.5–2 minutes per batch. Every request and response is cached, so re-running from the cache makes no new calls; `tests/test_rubric_v4.py` pins the cache keys of the judge, tie-break, requirements and critic requests. Token counts and wall time are logged per batch in `data/runs/<run-id>/llm_log.jsonl`. A v2 domain took 45–75 minutes. There is no API spend.

| Role | Model | Revision | License |
|---|---|---|---|
| Generator, critic, judge A, tie-break | `Qwen/Qwen3.8-27B-FP8` | `c3a462cc3d38` | Apache-2.0 |
| Generator, critic, judge B | `google/gemma-4-31B-it-qat-w4a16-ct` | `52f3f65bc7a0` | Apache-2.0 |

## Sources and licenses

- **wordfreq 3.1.1:** code Apache-2.0; word-frequency data CC BY-SA 4.0. Its data is a 2021 snapshot and is no longer updated. Redistributing Zipf values with the dataset needs attribution, and possibly share-alike terms. [Package metadata](https://pypi.org/project/wordfreq/3.1.1/) · [Upstream notice](https://github.com/rspeer/wordfreq/blob/master/NOTICE.md)
- **WordNet 3.0** (Princeton, via nltk): WordNet license, permissive with attribution.
- **English Wiktionary** (dump 2026-10-01, extracted by wiktextract, from kaikki.org): CC BY-SA 4.0 and GFDL. The judgment records include definitions from [Wiktionary contributors](https://en.wiktionary.org/). See the [source credits and CC BY-SA 4.0 terms](../README.md#license-and-sources) and the per-entry links in `wiktionary_sources.tsv` in the release reference archive.
- **Model outputs:** generated questions and answers come from the two Apache-2.0 models above.

## Known limitations

- **Judges checked against my labels only:** reference labels were written blind by Claude, not by independent humans (verification pending). The controls measure false accepts only on invented and wrong-domain words, not on subtle category errors.
- **Shared models:** the same two models generate and judge, so systematic blind spots shared by both are not caught.
- **Lexical frequency is a proxy.** Homographs make rare senses look common ("brake" the fern, Zipf 5.2; "takin" merged with "takin'"). Words below wordfreq's floor (about Zipf 1) are `missing`.
- **Dictionary as authority:** Wiktionary is crowd-edited and incomplete; real words it lacks are rejected (by design), and its tags decide variant names.
- **Inventories are candidate pools, not answer keys:** WordNet hyponyms are noisy (e.g. "hero" as a dish) and incomplete.

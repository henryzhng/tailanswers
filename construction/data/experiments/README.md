# Experiments: what each name means

The names are recorded inside items, configs and labels, so they are kept as they are. The chronology and every
decision are in `LAB_LOG.md`.

| Name | Role | Items |
|---|---|---|
| `lab-01` | Dev reference set, stratified from the v1 pilot; harness iteration, traces read | 300 |
| `lab-02-test` | Frozen test set, disjoint from dev; scored once per candidate set; labels read-only | 201 |
| `lab-03-ood` | Out-of-domain set: 26 hand-written questions from 8 unbuilt domains; scores only, traces never read | 176 |
| `probe-01` | The two hand-picked Foods questions that started the investigation (illustration only) | 86 |
| `rejudge-v3` | All 13,994 judged v1-pilot answers re-judged with F2 (lab decomposition v3 + Qwen tie-break) | 13,994 |
| `spec-contract` | "Question text is the contract" work: manual drift classifications (pilot, dry run), critic-draft run, leaf audit | – |
| `judge-check-v4` | Step 3b: fresh dry-run questions judged by rubric v4 and the v3 fallback; blind labels; pre-registered rule | 2,296 (150 labelled) |
| `v2-build-review` | Post-build review of the 12 v2 runs: counts, critic-rejection attribution, thin leaves, accepted controls (`scripts/lab/summarize_v2_build.py`); gate-threshold what-ifs `threshold_<zipf>_r<rare>_c<common>.json` (`scripts/lab/simulate_tail_threshold.py`); `critic_recovery_questions.jsonl`, the input of run `v2-critic-recovery` | 1,517 candidate questions |
| `v1.0-overlap` | Audit of answer overlap between held-out and seen questions in `data/v1.0`, with leaf-selection options (`scripts/lab/audit_overlap.py`); findings and proposed cleanup in `REPORT.md` | 1,029 questions |
| `spotcheck_labels.jsonl` | Source of the 52-item label spot-check sheet (`reports/label_spotcheck_2026-12-09.md`) | 52 |

**Files inside a set:**
- `items.jsonl`: item id, run, question id, word.
- `reference_labels.jsonl`: blind labels (yes / no / ambiguous).
- `reference_labels_contract.jsonl`: the same labels revised by the contract rules R1–R3; the originals are kept.
- `results*.jsonl`: one row per item, variant and judge. Suffixed files come from later runs (`--suffix`).
- `decompositions*.jsonl`: each question's requirement lists (lab decomposition v2, v3, v4).
- `config*.json`: settings, seeds and pre-registrations.
- `llm_log.jsonl`: compute.

**Lab variant names** (`rarebench/judge_lab.py`, at git tag `pre-cleanup-2026-12-10`):
- `decomposed{N}_evidence` checks the requirement list of lab decomposition vN against the Wiktionary senses.
- `_think` is the thinking tie-break.
- `decomposed4_evidence` is byte-identical to production rubric v4.

## Runs (`data/runs/`)

| Name | What |
|---|---|
| `slice-v0.2` | First slice build (rubric v1) |
| `v1-ANI`, `v1-FOD`, `v1-TOL` | v1 pilot (taxonomy v0.2, propose v1, critic v2, rubric v2); paused at 3 of 12 domains |
| `dryq-v0.3` | Questions-only dry run of the new generator (taxonomy v0.3, propose v2, critic v3); no answers |
| `v2-<DOMAIN>` | v2 full build, all 12 domains (taxonomy v0.3.1, propose v2, critic v3, rubric v4; critic-keep-v1, gates-v1). `questions_gates-v2.jsonl` in each holds the gates-v2 decisions (`scripts/apply_gates.py`) |
| `v2-critic-recovery` | The 54 v2 questions that critic-keep-v2 no longer rejects (49 broad; 5 narrow lost to an empty review, critic retried), all 12 domains, gates-v2 |
| `v1_status.txt`, `v2_status.txt` | Driver progress, times in UTC |

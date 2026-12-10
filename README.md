# TailAnswers: A Benchmark for Rare but Correct One-Word Answers

TailAnswers is a dataset for evaluating whether language models can produce rare, correct one-word answers to open-ended questions. Version 1.0 includes **1,032 questions** across 15 domains anchored in WordNet 3.0 noun synsets, as well as **29,118 seed answers**, judged by Qwen 3.8 27B-FP8 and Gemma 4 31B-it-qat-w4a16-ct.

## Data

| File | Contents |
| --- | --- |
| [questions.jsonl](data/questions.jsonl) | TailAnswers questions |
| [question_metadata.jsonl](data/question_metadata.jsonl) | Domain, leaf, question family, generation method, and scoring requirements for each question |
| [taxonomy.json](data/taxonomy.json) | Names for the 15 domains and 118 leaves of questions, with definitions and exclusions  |
| [seed_answers.jsonl](data/seed_answers.jsonl) | Accepted question-answer pairs |
| [manifest.json](manifest.json) | Dataset version and information |

Every TailAnswers question asks for a one-word, common noun. For example, "Name a one-word bird starting with B." is question ANI.BRD.letter.b.p0. These questions are labeled hierarchically:
1. Domain - ANI (questions about animals)
2. Leaf - BRD (questions about birds)
3. Question - letter.b.p0 (the specific question)

Out of the 1,032 released questions, 652 are template-generated questions and 380 were proposed by Qwen and Gemma. We gathered candidate answers from both models and from samples of the WordNet lists.

The questions are designed to admit multiple correct answers, lexically common and rare. After checking and judging the 2,192 candidate questions, we only kept questions with at least 10 distinct accepted answers, including at least two common answers (Zipf > 2.5) and two rare answers (Zipf ≤ 2.5, excluding variant names).

## Judging new answers

To judge answers to TailAnswers questions with our LLM-as-judge workflow, do the following:

Use Python 3.12–3.14 and a CUDA GPU (an A100 or better GPU with at least 40 GB of VRAM is highly recommended). The judges are Qwen 3.8 27B-FP8 and Gemma 4 31B-it-qat-w4a16-ct.

First, save `tailanswers-references-v1.0.tar.gz` from the v1.0 release assets under `assets/`. The archive contains the required Wiktionary index, WordNet 3.0, and source notices.

```bash
sha256sum -c <<'EOF'
adbf68ae8173329d923cb73c2b99c6a9b00d400dc64b2b232d98cdec879aa8d2  assets/tailanswers-references-v1.0.tar.gz
EOF
mkdir -p .cache/tailanswers
tar -xzf assets/tailanswers-references-v1.0.tar.gz -C .cache/tailanswers
```

The scorer looks for `.cache/tailanswers` beside the directory passed to `--data-dir`. To use a different location, extract the archive there and set `TAILANSWERS_CACHE_DIR` to that absolute path. You can run the scorer from another directory by passing absolute paths to `--data-dir` and `--responses`.

Install the Python dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

Then judge with `tailanswers-score`! For example, with `responses.jsonl` containing

```json
{"question_id":"ANI.BRD.letter.b.p0","raw_answer":"bittern"}
{"question_id":"ANI.BRD.letter.b.p0","raw_answer":"bat"}
```
run  `tailanswers-score --data-dir data --responses responses.jsonl > result.json` to obtain:

```json
{
  "scorer_version": "scorer-v5",
  "rubric_version": "rubric-v4",
  "summary": {
    "n_attempted": 2,
    "validity_rate": 0.5,
    "mean_valid_zipf": 2.09
  },
  "scores": [
    {
      "question_id": "ANI.BRD.letter.b.p0",
      "raw_answer": "bittern",
      "verdict": "accept",
      "zipf_frequency": 2.09
    },
    {
      "question_id": "ANI.BRD.letter.b.p0",
      "raw_answer": "bat",
      "verdict": "reject",
      "zipf_frequency": 4.3
    }
  ]
}
```
Code first checks that each answer is a single word, meets any letter and length constraints, and is attested as a common noun in English Wiktionary. Then, Qwen and Gemma independently use Wiktionary definitions to identify a word sense and check each requirement. When they disagree or either is uncertain, Qwen judges the answer again with reasoning enabled. The scorer marks an uncertain tie-break as `unresolved`.

For this question, bittern is accepted because it is a bird. Additionally, it is quite a rare word, with Zipf frequency 2.09. Bat is rejected because bats are mammals. `mean_valid_zipf` averages the observed frequencies of accepted answers. Add `--details` to include validation details and judge votes.

## License and sources

- **Scoring code and judge prompt** use the [MIT license](LICENSE).
- **TailAnswers dataset** uses [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Zipf values use Robyn Speer’s [wordfreq](https://github.com/rspeer/wordfreq/blob/master/NOTICE.md) 3.1.1 English large list. Its sources include Google Books Ngram Viewer, the Leeds Internet Corpus, Wikipedia, ParaCrawl, OpenSubtitles 2018, and freely available SUBTLEX lists by Marc Brysbaert and colleagues.
- **WordNet 3.0** uses [Princeton University’s license](https://wordnet.princeton.edu/license-and-commercial-use). Its original license text is included in the reference archive.
- **Wiktionary index** uses [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). TailAnswers filtered and converted [Kaikki’s extract](https://kaikki.org/dictionary/rawdata.html) of the 2026-10-01 English Wiktionary dump to SQLite. The reference archive includes entry links that [credit Wiktionary contributors](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_Content).

We sincerely thank the contributors to the open source projects which made this dataset creation possible.

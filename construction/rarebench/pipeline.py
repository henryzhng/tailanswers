"""Dataset construction: candidate questions -> critic -> answer exploration -> checks -> judges -> gates.

Every LLM call goes through the cache in rarebench.llm, so re-running a pipeline resumes from
where it stopped and reproduces earlier outputs. Rejected questions and answers are kept, with
reasons, in the run's output files.
"""

import random
import string
import zlib

from nltk.corpus import wordnet as wn

from rarebench.judge import RUBRIC_VERSION, judge_items
from rarebench.lexicon import answer_canonical_form, frequency_record, raw_zipf
from rarebench.llm import MODELS, extract_json, run_requests
from rarebench.normalize import check_format, constraint_failures
from rarebench import wiktionary
from rarebench.paths import PROMPTS_DIR
from rarebench.questions import (LETTER_MIN_COMMON, LETTER_MIN_RARE, LETTER_MIN_WORDS, RARE_ZIPF, category_words,
                                 question_family_id, render_prompt, slugify)

# ---------------------------------------------------------------- settings (all visible here)

GENERATOR_MODELS = ("qwen", "gemma")
GENERATION_SAMPLING = {  # model-card recommendations for non-thinking use
    "qwen": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 1.5},
    "gemma": {"temperature": 1.0, "top_p": 0.95, "top_k": 64},
}
NO_THINKING = {"enable_thinking": False}

# Candidate quotas per leaf. V1 aims at about 15 accepted questions per leaf with a family mix of
# letter 50% / property 25% / category 15% / combo 10%; about 3 in 4 candidates survive the critic
# and gates, so each leaf gets up to about 25 candidates. Sparse leaves get fewer letter questions.
LETTER_QUESTIONS_PER_LEAF = 12
COMBO_QUESTIONS_PER_LEAF = 3
PROPOSALS_PER_MODEL = 10
PROPERTY_QUESTIONS_PER_LEAF = 6
SUBGROUP_QUESTIONS_PER_LEAF = 3

EXPLORER_STRATEGIES = {
    "ordinary": "List correct answers as they come to mind.",
    "unfamiliar": ("Concentrate on correct answers that are less familiar: real, established words "
                   "that many people would not think of. Every answer must still be correct."),
    "systematic": ("Work systematically: think of the main subgroups of the category, then give "
                   "correct answers from as many different subgroups as you can."),
}
MAX_ANSWERS_PER_CALL = 30
INVENTORY_SAMPLE_PER_QUESTION = 20
INVENTORY_SAMPLE_PROPERTY_QUESTION = 8  # leaf words are mostly not filtered by the property
CONTROLS_PER_TYPE = 2

# gates-v2 (owner decision 2026-12-10; LAB_LOG): rare = Zipf <= 2.5, at least 2 rare and 2 common answers.
# gates-v1 (outline's provisional gates) was used by the v1 and v2 builds; their run files keep those decisions.
GATES_VERSION = "gates-v2"
GATES = {"min_accepted": 10, "min_rare": 2, "min_common": 2, "min_spread": 1.5, "tail_zipf": RARE_ZIPF}
GATES_V1 = {"min_accepted": 10, "min_rare": 3, "min_common": 2, "min_spread": 1.5, "tail_zipf": 3.0}

BANNED_PROPOSAL_WORDS = ("rare", "unusual", "obscure", "uncommon", "letter", "unknown", "exotic")

# Combo feasibility from inventories (looser than single-letter questions: explorers add more).
# gates-v1 builds used 5, 2, 1 at Zipf 3.
COMBO_MIN_WORDS, COMBO_MIN_RARE, COMBO_MIN_COMMON = 5, 1, 1


def _template(name: str) -> string.Template:
    return string.Template((PROMPTS_DIR / name).read_text())


def parsed_object(response: dict) -> dict:
    """The JSON object in a model response, or {} if there is none."""
    parsed = extract_json(response["text"])
    return parsed if isinstance(parsed, dict) else {}


def stable_seed(*parts) -> int:
    return zlib.crc32("|".join(map(str, parts)).encode()) % (2**31)


def generation_request(model_key: str, content: str, schema: dict, seed: int, max_tokens: int) -> dict:
    return {
        "messages": [{"role": "user", "content": content}],
        **GENERATION_SAMPLING[model_key],
        "max_tokens": max_tokens,
        "seed": seed,
        "json_schema": schema,
        "chat_template_kwargs": NO_THINKING,
    }


# ---------------------------------------------------------------- question records

def make_question(leaf: dict, family: str, noun_phrase: str, constraints: dict,
                  property_phrase: str | None, provenance: dict, taxonomy_version: str) -> dict:
    family_id = question_family_id(leaf["leaf_id"], family, constraints, property_phrase)
    return {
        "question_id": f"{family_id}.p0",  # p0 = the canonical phrasing of this family
        "question_family_id": family_id,
        "prompt": render_prompt(family, noun_phrase, constraints),
        "noun_phrase": noun_phrase,
        "family": family,
        "domain_id": leaf["domain_id"],
        "leaf_id": leaf["leaf_id"],
        "category_definition": leaf["definition"],
        "category_exclusions": leaf["exclusions"],
        "property_phrase": property_phrase,
        "constraints": constraints,
        "split": "unassigned",
        "generator_provenance": provenance,
        "rubric_version": RUBRIC_VERSION,
        "taxonomy_version": taxonomy_version,
    }


def _grouped_feasible(records: list[dict], key, min_words: int, min_rare: int, min_common: int) -> list:
    groups: dict = {}
    for record in records:
        groups.setdefault(key(record["word"]), []).append(record["zipf_frequency"])
    feasible = []
    for group_key, zipfs in sorted(groups.items()):
        rare = sum(z is not None and z <= RARE_ZIPF for z in zipfs)
        common = sum(z is not None and z > RARE_ZIPF for z in zipfs)
        if len(zipfs) >= min_words and rare >= min_rare and common >= min_common:
            feasible.append(group_key)
    return feasible


def templated_questions(leaf: dict, leaf_records: list[dict], seed: int, taxonomy_version: str) -> list[dict]:
    """Bottom-up candidates from the leaf inventory: plain category, initial letter, one combo."""
    from rarebench.questions import feasible_letters

    noun = leaf["question_noun"]
    provenance = {"method": "template_from_inventory", "seed": seed}
    questions = [make_question(leaf, "category", noun, {}, None, provenance, taxonomy_version)]

    rng = random.Random(stable_seed(seed, leaf["leaf_id"], "letters"))
    letters = feasible_letters(leaf_records)
    for letter in sorted(rng.sample(letters, min(LETTER_QUESTIONS_PER_LEAF, len(letters)))):
        questions.append(make_question(leaf, "letter", noun, {"starts_with": letter}, None, provenance, taxonomy_version))

    combos = [{"ends_with": e} for e in _grouped_feasible(
        leaf_records, lambda w: w[-1], LETTER_MIN_WORDS, LETTER_MIN_RARE, LETTER_MIN_COMMON)]
    combos += [{"starts_with": s, "length": n} for s, n in _grouped_feasible(
        leaf_records, lambda w: (w[0], len(w)), COMBO_MIN_WORDS, COMBO_MIN_RARE, COMBO_MIN_COMMON)]
    rng = random.Random(stable_seed(seed, leaf["leaf_id"], "combos"))
    for constraints in rng.sample(combos, min(COMBO_QUESTIONS_PER_LEAF, len(combos))):
        questions.append(make_question(leaf, "combo", noun, constraints, None, provenance, taxonomy_version))
    return questions


# ---------------------------------------------------------------- top-down proposals

PROPOSAL_SCHEMA = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "noun_phrase": {"type": "string"},
            "kind": {"type": "string", "enum": ["property", "subgroup"]},
            "example_answers": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["noun_phrase", "kind", "example_answers"],
    }}},
    "required": ["questions"],
}
DEDUPE_SCHEMA = {
    "type": "object",
    "properties": {"groups": {"type": "array", "items": {"type": "array", "items": {"type": "integer"}}}},
    "required": ["groups"],
}


def clean_noun_phrase(text: str) -> str | None:
    phrase = text.strip().rstrip(".").strip()
    for article in ("a ", "an ", "A ", "An "):
        if phrase.startswith(article):
            phrase = phrase[len(article):]
    if not phrase or len(phrase.split()) > 8:
        return None
    if any(word in phrase.lower() for word in BANNED_PROPOSAL_WORDS):
        return None
    return phrase[0].lower() + phrase[1:]


PROPOSE_PROMPT = "propose_questions_v2.txt"  # v2 (2026-12-09) adds the leaf's question noun and the
# self-contained / defining-property rules; v1 (v1 pilot) is at git tag pre-cleanup-2026-12-10.


def propose_questions(leaves: list[dict], seed: int, log_path) -> list[dict]:
    """Property and subgroup noun phrases from both generator models, per leaf."""
    template = _template(PROPOSE_PROMPT)
    proposals = []
    for model_key in GENERATOR_MODELS:
        requests = [generation_request(
            model_key,
            template.substitute(leaf_name=leaf["name"], definition=leaf["definition"],
                                exclusions=leaf["exclusions"], n=PROPOSALS_PER_MODEL,
                                question_noun=leaf["question_noun"]),
            PROPOSAL_SCHEMA, stable_seed(seed, leaf["leaf_id"], model_key, "propose"), 1500,
        ) for leaf in leaves]
        responses = run_requests(model_key, requests, stage="propose_questions", log_path=log_path)
        for leaf, response in zip(leaves, responses):
            parsed = parsed_object(response)
            for item in (parsed.get("questions") or [])[:PROPOSALS_PER_MODEL]:
                phrase = clean_noun_phrase(item.get("noun_phrase", ""))
                proposals.append({
                    "leaf_id": leaf["leaf_id"],
                    "noun_phrase": phrase,
                    "raw_noun_phrase": item.get("noun_phrase"),
                    "kind": item.get("kind"),
                    "example_answers": item.get("example_answers", []),
                    "model": MODELS[model_key].hf_id,
                    "prompt": PROPOSE_PROMPT.removesuffix(".txt"),
                    "status": "proposed" if phrase else "rejected_by_filter",
                })
    return proposals


def interleave_by_model(items: list[dict], first: int = 0) -> list[dict]:
    """Alternate generator models (A, B, A, B, ...; then leftovers) so neither dominates.
    `first` picks which model leads."""
    models = list(GENERATOR_MODELS[first:]) + list(GENERATOR_MODELS[:first])
    by_model = [[p for p in items if p["model"] == MODELS[m].hf_id] for m in models]
    shortest = min(map(len, by_model))
    return [p for pair in zip(*by_model) for p in pair] + [p for group in by_model for p in group[shortest:]]


def dedupe_proposals(leaves: list[dict], proposals: list[dict], seed: int, log_path) -> None:
    """Mark near-duplicate proposals within each leaf (one LLM call per leaf). Edits in place."""
    template = _template("dedupe_questions_v1.txt")
    per_leaf = {}
    for leaf in leaves:
        seen_slugs, items = set(), []
        leaf_props = [p for p in proposals if p["leaf_id"] == leaf["leaf_id"] and p["status"] == "proposed"]
        for proposal in interleave_by_model(leaf_props):
            slug = slugify(proposal["noun_phrase"])
            if slug in seen_slugs:
                proposal["status"] = "rejected_duplicate"
                continue
            seen_slugs.add(slug)
            items.append(proposal)
        per_leaf[leaf["leaf_id"]] = items

    leaf_ids = [leaf_id for leaf_id, items in per_leaf.items() if len(items) > 1]
    names = {leaf["leaf_id"]: leaf["name"] for leaf in leaves}
    requests = []
    for leaf_id in leaf_ids:
        numbered = "\n".join(f"{i + 1}. Name a {p['noun_phrase']}." for i, p in enumerate(per_leaf[leaf_id]))
        content = template.substitute(leaf_name=names[leaf_id], numbered_list=numbered)
        requests.append({"messages": [{"role": "user", "content": content}], "temperature": 0.0,
                         "max_tokens": 400, "seed": seed, "json_schema": DEDUPE_SCHEMA,
                         "chat_template_kwargs": NO_THINKING})
    responses = run_requests("qwen", requests, stage="dedupe_questions", log_path=log_path) if requests else []
    for leaf_id, response in zip(leaf_ids, responses):
        items = per_leaf[leaf_id]
        groups = parsed_object(response).get("groups") or []
        for group in groups:
            members = sorted(i - 1 for i in group if isinstance(i, int) and 0 < i <= len(items))
            for duplicate in members[1:]:
                items[duplicate]["status"] = "rejected_duplicate"


def questions_from_proposals(leaves: list[dict], proposals: list[dict], taxonomy_version: str) -> list[dict]:
    questions = []
    for leaf_index, leaf in enumerate(leaves):
        kept = [p for p in proposals if p["leaf_id"] == leaf["leaf_id"] and p["status"] == "proposed"]
        for kind, family, limit in (("property", "property", PROPERTY_QUESTIONS_PER_LEAF),
                                    ("subgroup", "category", SUBGROUP_QUESTIONS_PER_LEAF)):
            # Alternate models within each kind, and alternate which model leads from leaf to leaf.
            ordered = interleave_by_model([p for p in kept if p["kind"] == kind], first=leaf_index % 2)
            for proposal in ordered[:limit]:
                provenance = {"method": "llm_proposal", "model": proposal["model"],
                              "prompt": proposal["prompt"], "kind": kind}
                questions.append(make_question(leaf, family, proposal["noun_phrase"], {},
                                               proposal["noun_phrase"], provenance, taxonomy_version))
                proposal["status"] = "selected"
            for proposal in ordered[limit:]:
                proposal["status"] = "not_selected_over_quota"
    return questions


# ---------------------------------------------------------------- question critic

# critic_v3 (2026-12-09, "the question text is the contract") sees the question, its requirement list, the leaf noun,
# definition and exclusions, lists words a fair quiz master would accept that fall outside the category, and rates
# seven criteria. One run on the pilot (reports/spec_contract_2026-12-09.md): Qwen's self_contained flag finds drift
# (24/34 clear cases, 6% flags elsewhere, mostly real); Gemma misreads it (36% flags elsewhere); "defining" caught 1
# of 14 contingent properties and "faithful" was used by Gemma as a second drift flag. So the keep rule is computed
# in code (critic_keeps); "defining", "faithful" and the models' own verdicts are recorded but not used.
# Earlier critics (v1, v2: the pilot and slice) are at git tag pre-cleanup-2026-12-10.
CRITIC_PROMPT = "critic_v3.txt"
CRITIC_CRITERIA = ("clear", "objective", "natural", "no_trick", "self_contained", "defining", "faithful")
CRITIC_V3_BOTH = ("clear", "objective", "natural", "no_trick")
CRITIC_V3_QWEN = ("self_contained",)
CRITIC_KEEP_RULES = ("critic-keep-v1", "critic-keep-v2")
CRITIC_KEEP_RULE = "critic-keep-v2"
# An unparsed review (whitespace loop under guided JSON decoding, seen in the v2 build) is retried once with
# some sampling, since a greedy retry repeats the loop.
CRITIC_RETRY_SAMPLING = {"temperature": 0.3, "seed": 1}


def critic_keeps(reviews: list[dict], narrow: bool = True, keep_rule: str = None) -> bool:
    """Whether a question survives the critic, given both models' reviews.
    critic-keep-v1 (v2 build): both models must pass CRITIC_V3_BOTH; Qwen's drift flag (self_contained) counts
    for narrow (proposed) questions only. Broad questions all use their leaf's question_noun, so their drift is a
    property of the leaf, decided once in the taxonomy (v0.3 audit). On broad questions Qwen's flag was noisy (8.6% /
    10.5% flags on clean questions, pilot / dry run, clustered by leaf so whole leaves were lost; narrow: 3.5% /
    3.8%, catching 19 of 23 clear cases).
    critic-keep-v2 (2026-12-10, LAB_LOG): the same reasoning for every criterion. Broad questions are not filtered
    by the critic (Gemma's objective/no_trick flags on them varied within a leaf with the letter alone, i.e. noise
    about the noun); their reviews stay in the records for the leaf-level taxonomy review. Narrow: as in v1."""
    keep_rule = keep_rule or CRITIC_KEEP_RULE
    if keep_rule not in CRITIC_KEEP_RULES:
        raise ValueError(f"unknown keep rule {keep_rule}")
    if keep_rule == "critic-keep-v2" and not narrow:
        return True
    qwen = [r for r in reviews if r.get("model") == MODELS["qwen"].hf_id]
    return (len(reviews) == len(GENERATOR_MODELS) and len(qwen) == 1
            and all(r.get(c) is True for r in reviews for c in CRITIC_V3_BOTH)
            and (not narrow or all(qwen[0].get(c) is True for c in CRITIC_V3_QWEN)))


CRITIC_SCHEMA = {
    "type": "object",
    # string caps: in the dry run (2026-12-09) Qwen deliberated inside the strings and hit the token limit
    # on 23 of 644 reviews, which then counted as rejections
    "properties": {"outside_examples": {"type": "array", "items": {"type": "string", "maxLength": 40}, "maxItems": 5},
                   **{name: {"type": "boolean"} for name in CRITIC_CRITERIA},
                   "problems": {"type": "string", "maxLength": 400},
                   "verdict": {"type": "string", "enum": ["keep", "reject"]}},
    "required": ["outside_examples", *CRITIC_CRITERIA, "problems", "verdict"],
}


def critique_questions(questions: list[dict], leaves_by_id: dict, log_path) -> dict:
    """Both models review every question (with its requirement list, rarebench.requirements); whether it is kept is
    decided by critic_keeps()."""
    template = _template(CRITIC_PROMPT)
    reviews = {q["question_id"]: [] for q in questions}
    for model_key in GENERATOR_MODELS:
        requests = []
        for q in questions:
            leaf = leaves_by_id[q["leaf_id"]]
            content = template.substitute({
                "question": q["prompt"], "leaf_name": leaf["name"], "definition": leaf["definition"],
                "question_noun": leaf["question_noun"], "exclusions": leaf["exclusions"],
                "requirements": "\n".join(f"{i}. {r}" for i, r in enumerate(q["requirements"], 1))})
            requests.append({"messages": [{"role": "user", "content": content}], "temperature": 0.0,
                             "max_tokens": 1200, "seed": 0, "json_schema": CRITIC_SCHEMA,
                             "chat_template_kwargs": NO_THINKING})
        responses = run_requests(model_key, requests, stage="critic", log_path=log_path)
        parsed = [parsed_object(response) for response in responses]
        failed = [i for i, p in enumerate(parsed) if not p]
        if failed:
            retries = run_requests(model_key, [requests[i] | CRITIC_RETRY_SAMPLING for i in failed],
                                   stage="critic_retry", log_path=log_path)
            for i, response in zip(failed, retries):
                parsed[i] = {**parsed_object(response), "retried_unparsed": True}
        for q, p in zip(questions, parsed):
            reviews[q["question_id"]].append({"model": MODELS[model_key].hf_id, **p})
    return reviews


# ---------------------------------------------------------------- answer candidates

EXPLORER_SCHEMA = {
    "type": "object",
    "properties": {"answers": {"type": "array", "items": {"type": "string"}, "maxItems": MAX_ANSWERS_PER_CALL}},
    "required": ["answers"],
}


def explore_answers(questions: list[dict], seed: int, log_path) -> dict:
    """Raw candidate answers per question: generator models x explorer strategies."""
    template = _template("explore_answers_v1.txt")
    candidates = {q["question_id"]: [] for q in questions}
    for model_key in GENERATOR_MODELS:
        requests, owners = [], []
        for q in questions:
            for strategy, instruction in EXPLORER_STRATEGIES.items():
                content = template.substitute(question=q["prompt"], strategy=instruction, max_answers=MAX_ANSWERS_PER_CALL)
                requests.append(generation_request(model_key, content, EXPLORER_SCHEMA,
                                                   stable_seed(seed, q["question_id"], model_key, strategy), 800))
                owners.append((q["question_id"], strategy))
        responses = run_requests(model_key, requests, stage="explore_answers", log_path=log_path)
        for (question_id, strategy), response in zip(owners, responses):
            parsed = parsed_object(response)
            for raw in (parsed.get("answers") or [])[:MAX_ANSWERS_PER_CALL]:
                if isinstance(raw, str):
                    candidates[question_id].append({"raw": raw, "source": f"{MODELS[model_key].hf_id}:{strategy}"})
    return candidates


def _frequency_band(zipf: float | None) -> str:
    if zipf is None:
        return "missing"
    return "le2" if zipf <= 2 else "le3" if zipf <= 3 else "le4" if zipf <= 4 else "gt4"


def inventory_candidates(question: dict, leaf_records: list[dict], seed: int) -> list[dict]:
    """A frequency-stratified sample of inventory words that satisfy the letter/length constraints."""
    eligible = [r for r in leaf_records if not constraint_failures(r["word"], question["constraints"])]
    limit = INVENTORY_SAMPLE_PROPERTY_QUESTION if question["property_phrase"] else INVENTORY_SAMPLE_PER_QUESTION
    rng = random.Random(stable_seed(seed, question["question_id"], "inventory"))
    bands: dict = {}
    for record in eligible:
        bands.setdefault(_frequency_band(record["zipf_frequency"]), []).append(record["word"])
    for words in bands.values():
        rng.shuffle(words)
    sample = []
    while len(sample) < limit and any(bands.values()):
        for band in sorted(bands):
            if bands[band] and len(sample) < limit:
                sample.append(bands[band].pop())
    return [{"raw": word, "source": "wordnet_inventory"} for word in sample]


VOWELS, CONSONANTS = "aeiou", "bcdfghjklmnprstvwz"


def invented_word(base: str, constraints: dict, rng: random.Random) -> str | None:
    """Change one interior letter (vowel for vowel, consonant for consonant) to make a
    plausible-looking non-word. Returns None if the result might be a real word."""
    position = rng.randrange(1, len(base) - 1)
    pool = VOWELS if base[position] in VOWELS else CONSONANTS
    replacement = rng.choice([c for c in pool if c != base[position]])
    word = base[:position] + replacement + base[position + 1:]
    if (wn.synsets(word) or raw_zipf(word) is not None or wiktionary.senses(word)
            or constraint_failures(word, constraints)):
        return None
    return word


def control_candidates(question: dict, leaf_records: list[dict], other_domain_records: list[dict],
                       domain_words: set, seed: int) -> list[dict]:
    """Expected-reject controls used to measure judge false accepts (never seed answers)."""
    rng = random.Random(stable_seed(seed, question["question_id"], "controls"))
    constraints = question["constraints"]
    controls = []

    bases = [r["word"] for r in leaf_records if len(r["word"]) >= 5 and not constraint_failures(r["word"], constraints)]
    attempts = 0
    while bases and len(controls) < CONTROLS_PER_TYPE and attempts < 200:
        attempts += 1
        word = invented_word(rng.choice(bases), constraints, rng)
        if word and word not in {c["raw"] for c in controls}:
            controls.append({"raw": word, "source": "control_invented"})

    wrong = [r["word"] for r in other_domain_records
             if r["zipf_frequency"] is not None and r["word"] not in domain_words
             and not constraint_failures(r["word"], constraints)]
    for word in rng.sample(sorted(set(wrong)), min(CONTROLS_PER_TYPE, len(set(wrong)))):
        controls.append({"raw": word, "source": "control_wrong_category"})
    return controls


def answer_records(question: dict, candidates: list[dict]) -> list[dict]:
    """Deterministic checks and frequency for one question's raw candidates, merged by normalized form."""
    records: dict = {}
    for candidate in candidates:
        fmt = check_format(candidate["raw"])
        key = fmt.normalized if fmt.ok else f"raw:{candidate['raw']}"
        if key in records:
            records[key]["provenance"].append(candidate["source"])
            continue
        record = {
            "question_id": question["question_id"],
            "raw_answer": candidate["raw"],
            "normalized_answer": fmt.normalized,
            "canonical_answer": None,
            "canonical_entity_id": None,  # entity linking is not implemented in V1
            "deterministic_status": "ok",
            "format_reason": fmt.reason,
            "constraint_failures": [],
            "attestation_status": None,
            "zipf_frequency": None,
            "frequency_status": None,
            "rarity_score": None,
            "provenance": [candidate["source"]],
        }
        if not fmt.ok:
            record["deterministic_status"] = "format"
        else:
            canonical = answer_canonical_form(fmt.normalized)
            failures = sorted(set(constraint_failures(fmt.normalized, question["constraints"]))
                              | set(constraint_failures(canonical, question["constraints"])))
            attestation = wiktionary.attestation(fmt.normalized)["status"]
            record.update(canonical_answer=canonical, constraint_failures=failures, attestation_status=attestation,
                          **frequency_record(fmt.normalized))
            if failures:
                record["deterministic_status"] = "constraint"
            elif {fmt.normalized, canonical} & category_words(question.get("noun_phrase")):
                record["deterministic_status"] = "category_name"
            elif attestation != "attested":
                record["deterministic_status"] = "unattested"
        records[key] = record

    for record in records.values():
        sources = set(record["provenance"])
        record["is_control"] = bool(sources) and all(s.startswith("control_") for s in sources)
    return list(records.values())


# ---------------------------------------------------------------- gates

def gate_results(answers: list[dict], gates: dict | None = None) -> dict:
    """Question-level quality gates over accepted, non-control answers (counted by canonical form).
    Variant-name answers (archaic synonyms etc.) count as valid but not as rare answers.
    gates: GATES (current, gates-v2) unless given, e.g. GATES_V1 to reproduce the v1/v2 build decisions."""
    gates = gates or GATES
    zipf_by_canonical, variant = {}, {}
    for answer in answers:
        if answer.get("verdict") == "accept" and not answer["is_control"]:
            zipf_by_canonical.setdefault(answer["canonical_answer"], answer["zipf_frequency"])
            variant[answer["canonical_answer"]] = variant.get(answer["canonical_answer"], True) and answer.get("variant_name", False)
    zipfs = [z for z in zipf_by_canonical.values() if z is not None]
    n_rare = sum(z is not None and z <= gates["tail_zipf"] and not variant[c] for c, z in zipf_by_canonical.items())
    n_common = sum(z > gates["tail_zipf"] for z in zipfs)
    spread = (max(zipfs) - min(zipfs)) if zipfs else 0.0
    failures = []
    if len(zipf_by_canonical) < gates["min_accepted"]:
        failures.append("too_few_accepted")
    if n_rare < gates["min_rare"]:
        failures.append("too_few_rare")
    if n_common < gates["min_common"]:
        failures.append("too_few_common")
    if spread < gates["min_spread"]:
        failures.append("frequency_spread_too_small")
    return {
        "n_accepted_distinct": len(zipf_by_canonical),
        "n_accepted_rare": n_rare,
        "n_accepted_common": n_common,
        "n_accepted_frequency_missing": len(zipf_by_canonical) - len(zipfs),
        "n_accepted_variant_name": sum(variant.values()),
        "zipf_spread": round(spread, 2),
        "gate_failures": failures,
        "passes_gates": not failures,
    }


def judge_answers(questions: list[dict], records_by_question: dict, log_path) -> None:
    """Run the judges on every deterministic-ok answer; edits the answer records in place."""
    items, owners = [], []
    for q in questions:
        for record in records_by_question[q["question_id"]]:
            if record["deterministic_status"] == "ok":
                items.append({"question": q, "word": record["normalized_answer"]})
                owners.append(record)
            else:
                reason = record["deterministic_status"]
                if reason == "unattested":
                    reason = f"unattested_{record['attestation_status']}"
                record.update(verdict="reject", verdict_reason=f"deterministic_{reason}", variant_name=False,
                              judge_votes=[], evidence=None, rubric_version=q.get("rubric_version", RUBRIC_VERSION))
    judgments = judge_items(items, stage="construction", log_path=log_path)
    for record, judgment in zip(owners, judgments):
        record.update(verdict=judgment["verdict"], verdict_reason=judgment["verdict_reason"],
                      variant_name=judgment["variant_name"], judge_votes=judgment["judge_votes"],
                      evidence=judgment["evidence"], rubric_version=judgment["rubric_version"])

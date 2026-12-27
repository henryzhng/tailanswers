"""Word frequency (wordfreq) and dictionary lookups (WordNet 3.0 via nltk).

Frequency rule (v3): an answer's Zipf frequency is the MAXIMUM over its surface form, its WordNet
and checked Wiktionary base forms (e.g. singular; see wiktionary_base_forms), and their spelling variants from both sources. So "tigers" is never rarer than "tiger",
and "aluminium" is never rarer than "aluminum". A word absent from the wordfreq list is
`missing`, never "maximally rare".

WordNet is also used for (a) each leaf's reference inventory and (b) the evidence shown to judges
in the second review round. It is never shown to the model being evaluated.
"""

import importlib.metadata
from functools import lru_cache

import rarebench  # noqa: F401  (sets project-local NLTK_DATA before nltk loads)
from nltk.corpus import wordnet as wn
from wordfreq import zipf_frequency

WORDFREQ_VERSION = importlib.metadata.version("wordfreq")
WORDFREQ_WORDLIST = "large"
FREQUENCY_SOURCE = f"wordfreq=={WORDFREQ_VERSION} (en, wordlist={WORDFREQ_WORDLIST})"
FREQUENCY_RULE_VERSION = "freq-v3-max-over-wordnet-and-checked-wiktionary-base-forms-and-spelling-variants"
# canonical-v2 and freq-v3 (owner-approved 2026-12-10): Wiktionary "form of" links are followed only for words WordNet
# lacks, or as plain singular/plural pairs. canonical-v1 / freq-v2 followed every link (sheet -> shit, owlet -> owl).
CANONICAL_RULE = "canonical-v2"
WORDNET_SOURCE = f"WordNet {wn.get_version()} via nltk=={importlib.metadata.version('nltk')}"

# Bounded rarity: zipf 6 (very common) -> 0, zipf 1 (wordfreq's floor) -> 1.
RARITY_ZIPF_HIGH = 6.0
RARITY_ZIPF_RANGE = 5.0


def raw_zipf(word: str) -> float | None:
    """Zipf frequency of exactly this string, or None if wordfreq has no observation."""
    z = zipf_frequency(word, "en", wordlist=WORDFREQ_WORDLIST)
    return z if z > 0 else None


def rarity_score(zipf: float | None) -> float | None:
    if zipf is None:
        return None
    return min(1.0, max(0.0, (RARITY_ZIPF_HIGH - zipf) / RARITY_ZIPF_RANGE))


# ---------------------------------------------------------------- WordNet helpers

def is_plain_word(lemma_name: str) -> bool:
    """A single lowercase ASCII word: excludes multiword terms and capitalized proper names."""
    return lemma_name.isascii() and lemma_name.isalpha() and lemma_name.islower()


def common_noun_synsets(word: str) -> list:
    """Noun senses where `word` itself is a lowercase lemma and the sense is not a named individual."""
    senses = []
    for synset in wn.synsets(word, pos=wn.NOUN):
        if synset.instance_hypernyms():
            continue
        if any(lemma.name() == word for lemma in synset.lemmas()):
            senses.append(synset)
    return senses


@lru_cache(maxsize=None)
def base_forms(word: str) -> tuple[str, ...]:
    """WordNet's candidate base forms of `word` as a common noun (may include `word` itself)."""
    candidates = wn._morphy(word, wn.NOUN)  # all forms present in WordNet's noun index
    return tuple(form for form in candidates if common_noun_synsets(form))


@lru_cache(maxsize=None)
def canonical_form(word: str) -> str:
    """Form used to deduplicate answers: the word itself if WordNet lists it as a common noun,
    otherwise its first base form (tigers -> tiger), otherwise the word unchanged."""
    forms = base_forms(word)
    if word in forms:
        return word
    return forms[0] if forms else word


def _plural_pair(a: str, b: str) -> bool:
    return a in (b + "s", b + "es") or b in (a + "s", a + "es")


def wiktionary_base_forms(word: str) -> list[str]:
    """Wiktionary lemmas of `word` as an inflected form ("plural of tiger"), single words only.

    Wiktionary also links words that have meanings of their own to unrelated lemmas (sheet -> shit, skipper -> skip,
    quire -> choir). So when WordNet knows the word, only plain singular/plural pairs are kept (pajama -> pajamas).
    """
    from rarebench import wiktionary

    lemmas = [lemma for lemma in wiktionary.attestation(word)["lemmas"] if lemma.isalpha()]
    if base_forms(word):
        return [lemma for lemma in lemmas if _plural_pair(word, lemma)]
    return lemmas


def answer_canonical_form(word: str) -> str:
    """Form used to count distinct answers and, with the word itself, to check letter constraints (CANONICAL_RULE):
    WordNet's form (the word if WordNet lists it as a common noun, else its base form: tigers -> tiger), else
    Wiktionary's lemma for an inflected form WordNet lacks, else the word itself. A plain plural with no meaning of
    its own maps to its singular even when WordNet lists it (shoes -> shoe; darts, a game, stays darts)."""
    from rarebench import wiktionary

    forms = base_forms(word)
    if word in forms:
        plural_of = [lemma for lemma in wiktionary_base_forms(word) if word in (lemma + "s", lemma + "es")]
        return plural_of[0] if plural_of and not wiktionary.has_own_noun_senses(word) else word
    if forms:
        return forms[0]
    lemmas = wiktionary_base_forms(word)
    return lemmas[0] if lemmas else word


def _edit_distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, start=1):
        current = [i]
        for j, char_b in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char_a != char_b)))
        previous = current
    return previous[-1]


@lru_cache(maxsize=None)
def spelling_variants(word: str) -> tuple[str, ...]:
    """Other spellings of `word` that WordNet lists in the same sense (colour/color, tyre/tire).

    Synonyms (puma/cougar) are excluded by requiring a small edit distance.
    """
    variants = set()
    for synset in common_noun_synsets(word):
        for lemma in synset.lemmas():
            other = lemma.name()
            if other == word or not is_plain_word(other):
                continue
            max_distance = 1 if min(len(word), len(other)) < 6 else 2
            if _edit_distance(word, other) <= max_distance:
                variants.add(other)
    return tuple(sorted(variants))


def frequency_record(word: str) -> dict:
    """Frequency fields for a normalized (lowercase) answer word."""
    from rarebench import wiktionary  # needs the built index (scripts/build_wiktionary_index.py)

    forms = {word}
    for base in base_forms(word):
        forms.add(base)
        forms.update(spelling_variants(base))
    forms.update(spelling_variants(word))
    for lemma in wiktionary_base_forms(word):
        forms.add(lemma)
        forms.update(wiktionary.spelling_variants(lemma))
    forms.update(wiktionary.spelling_variants(word))
    forms = {form for form in forms if form.isascii() and form.isalpha()}  # single words only

    observed = {form: raw_zipf(form) for form in sorted(forms)}
    observed = {form: z for form, z in observed.items() if z is not None}
    if observed:
        best_form = max(observed, key=observed.get)
        zipf = observed[best_form]
    else:
        best_form, zipf = None, None

    return {
        "surface_zipf": raw_zipf(word),
        "zipf_frequency": zipf,
        "zipf_source_form": best_form,
        "frequency_forms": sorted(forms),
        "frequency_status": "observed" if zipf is not None else "missing",
        "rarity_score": rarity_score(zipf),
    }


# ---------------------------------------------------------------- leaf inventories

def _all_hyponyms(synset) -> set:
    return set(synset.closure(lambda s: s.hyponyms()))


def leaf_inventory(anchor_names: list[str], exclude_names: list[str]) -> list[str]:
    """Single-word common nouns below the anchor synsets, minus excluded subtrees.

    The anchors' own lemmas are left out ("bird" is not an answer to "Name a bird").
    """
    included, anchor_lemmas = set(), set()
    for name in anchor_names:
        anchor = wn.synset(name)
        included |= _all_hyponyms(anchor)
        anchor_lemmas |= {lemma.name() for lemma in anchor.lemmas()}
    for name in exclude_names:
        excluded = wn.synset(name)
        included -= _all_hyponyms(excluded) | {excluded}

    words = set()
    for synset in included:
        for lemma in synset.lemmas():
            if is_plain_word(lemma.name()) and lemma.name() not in anchor_lemmas:
                words.add(lemma.name())
    return sorted(words)


# ---------------------------------------------------------------- judge evidence

def wordnet_evidence(word: str, max_senses: int = 6) -> str | None:
    """Plain-text dictionary evidence for a word, or None when WordNet has no noun entry."""
    lines = []
    forms = base_forms(word) or (word,)
    for form in forms:
        for synset in wn.synsets(form, pos=wn.NOUN)[:max_senses]:
            names = ", ".join(lemma.name().replace("_", " ") for lemma in synset.lemmas())
            if synset.instance_hypernyms():
                kind = synset.instance_hypernyms()[0].lemmas()[0].name().replace("_", " ")
                lines.append(f'- "{form}" [{names}]: {synset.definition()} (a specific named individual: an instance of {kind})')
                continue
            path = synset.hypernym_paths()[0]
            chain = " > ".join(s.lemmas()[0].name().replace("_", " ") for s in path[-7:-1])
            lines.append(f'- "{form}" [{names}]: {synset.definition()} (is a kind of: {chain})')
    return "\n".join(lines) if lines else None

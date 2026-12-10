"""Noun canonicalization, corpus frequency, and Wiktionary evidence."""

import importlib.metadata
import json
import os
import re
import sqlite3
import unicodedata
from functools import lru_cache
from pathlib import Path

from nltk.corpus import wordnet as wn
from wordfreq import zipf_frequency

from tailanswers import cache_dir


WORDFREQ_VERSION = importlib.metadata.version("wordfreq")
WORDFREQ_WORDLIST = "large"
FREQUENCY_SOURCE = f"wordfreq=={WORDFREQ_VERSION} (en, wordlist={WORDFREQ_WORDLIST})"
FREQUENCY_RULE_VERSION = "freq-v3-max-over-wordnet-and-checked-wiktionary-base-forms-and-spelling-variants"
SNAPSHOT = "wiktextract-enwiktionary-2026-10-01"
ATTESTATION_SOURCE = f"English Wiktionary via wiktextract/kaikki.org ({SNAPSHOT})"

VARIANT_TAGS = {"archaic", "obsolete", "dialectal", "informal", "colloquial", "slang"}
NOT_ATTESTING_TAGS = {"misspelling"}
MAX_JUDGE_SENSES = 20
MAX_GLOSS_CHARS = 200


# Word forms and frequency

def is_plain_word(lemma_name: str) -> bool:
    return lemma_name.isascii() and lemma_name.isalpha() and lemma_name.islower()


def common_noun_synsets(word: str) -> list:
    senses = []
    for synset in wn.synsets(word, pos=wn.NOUN):
        if synset.instance_hypernyms():
            continue
        if any(lemma.name() == word for lemma in synset.lemmas()):
            senses.append(synset)
    return senses


@lru_cache(maxsize=None)
def base_forms(word: str) -> tuple[str, ...]:
    candidates = wn._morphy(word, wn.NOUN)
    return tuple(form for form in candidates if common_noun_synsets(form))


def _plural_pair(a: str, b: str) -> bool:
    return a in (b + "s", b + "es") or b in (a + "s", a + "es")


def wiktionary_base_forms(word: str) -> list[str]:
    """Keep only regular plural links when WordNet already knows the word."""
    lemmas = [lemma for lemma in attestation(word)["lemmas"] if lemma.isalpha()]
    if base_forms(word):
        return [lemma for lemma in lemmas if _plural_pair(word, lemma)]
    return lemmas


def answer_canonical_form(word: str) -> str:
    """Return the noun form used for constraint checks."""
    forms = base_forms(word)
    if word in forms:
        plural_of = [lemma for lemma in wiktionary_base_forms(word) if word in (lemma + "s", lemma + "es")]
        return plural_of[0] if plural_of and not has_own_noun_senses(word) else word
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
def wordnet_spelling_variants(word: str) -> tuple[str, ...]:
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


@lru_cache(maxsize=None)
def answer_zipf(word: str) -> float | None:
    """Use the highest observed Zipf frequency among base forms and spellings."""
    forms = {word}
    for base in {word, *base_forms(word)}:
        forms.add(base)
        forms.update(wordnet_spelling_variants(base))
    for lemma in {word, *wiktionary_base_forms(word)}:
        forms.add(lemma)
        forms.update(wiktionary_spelling_variants(lemma))
    frequencies = [zipf_frequency(form, "en", wordlist=WORDFREQ_WORDLIST)
                   for form in forms if form.isascii() and form.isalpha()]
    highest = max(frequencies, default=0.0)
    return highest if highest > 0 else None


# Wiktionary lookups

@lru_cache(maxsize=1)
def _connection() -> sqlite3.Connection:
    index = Path(os.environ.get("TAILANSWERS_WIKTIONARY_INDEX", cache_dir() / "wiktionary.sqlite")).expanduser().resolve()
    if not index.exists():
        raise FileNotFoundError(f"Wiktionary index missing at {index}. Extract the reference bundle.")
    connection = sqlite3.connect(f"{index.as_uri()}?mode=ro", uri=True, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return connection


def senses(word: str) -> list[dict]:
    rows = _connection().execute(
        "SELECT word, pos, gloss, tags, categories, form_of, alt_of, synonym_of "
        "FROM senses WHERE word_lower = ? ORDER BY entry_index, sense_index", (word.lower(),)).fetchall()
    result = []
    for row in rows:
        sense = dict(row)
        for key in ("tags", "categories", "form_of", "alt_of", "synonym_of"):
            sense[key] = json.loads(sense[key])
        result.append(sense)
    return result


def _letters(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalpha())


def is_spelling_of(word: str, other: str) -> bool:
    a, b = _letters(word), _letters(other)
    return a == b or (min(len(a), len(b)) >= 5 and _edit_distance(a, b) <= 2)


_SPELLING_GLOSS = re.compile(r"(alternative|archaic|obsolete|nonstandard)?\s*spelling of")


def _strip_accents(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))


def is_variant_sense(sense: dict) -> bool:
    """Treat alternate names and marked registers as variant senses."""
    if VARIANT_TAGS & set(sense["tags"]):
        return True
    # Spelling changes and shortened names are exempt unless tagged above.
    targets = [t for t in sense["alt_of"] + sense["synonym_of"] if t]
    if not targets or _SPELLING_GLOSS.match(sense["gloss"].strip().lower()):
        return False
    word = _strip_accents(sense["word"].lower())
    for target in targets:
        target = _strip_accents(target.lower())
        if not is_spelling_of(word, target) and word not in re.split(r"[\s\-]+", target):
            return True
    return False


def _common_noun_senses(word: str) -> list[dict]:
    return [s for s in senses(word)
            if s["pos"] == "noun" and s["word"] == word and not NOT_ATTESTING_TAGS & set(s["tags"])]


def has_own_noun_senses(word: str) -> bool:
    return any("form-of" not in s["tags"] for s in _common_noun_senses(word))


@lru_cache(maxsize=None)
def attestation(word: str) -> dict:
    own = _common_noun_senses(word)
    # Inflected forms ("plural of tiger") attest through their lemma.
    lemmas = sorted({lemma for s in own if "form-of" in s["tags"] for lemma in s["form_of"] if lemma})
    lemma_senses = [s for lemma in lemmas for s in _common_noun_senses(lemma) if "form-of" not in s["tags"]]
    meaning_senses = [s for s in own if "form-of" not in s["tags"]] + lemma_senses

    if meaning_senses:
        current = any("obsolete" not in s["tags"] for s in meaning_senses)
        status = "attested" if current else "obsolete_only"
    else:
        everything = senses(word)
        if any(s["pos"] == "noun" and s["word"] == word for s in everything):
            status = "misspelling_only"
        elif any(s["pos"] == "noun" for s in everything):
            status = "capitalized_only"
        elif everything:
            status = "proper_name_only"
        else:
            status = "absent"
    return {
        "status": status,
        "lemmas": lemmas,
        "senses": meaning_senses,
    }


def wiktionary_spelling_variants(word: str) -> list[str]:
    rows = _connection().execute("SELECT form FROM forms WHERE word_lower = ? AND word = ?", (word.lower(), word)).fetchall()
    return sorted({form for (form,) in rows if form.islower() and form != word})


def display_gloss(sense: dict) -> str:
    """Use the subsense gloss after the parent gloss."""
    gloss = sense["gloss"].split(" / ")[-1]
    return gloss if len(gloss) <= MAX_GLOSS_CHARS else gloss[:MAX_GLOSS_CHARS - 1] + "…"


def judge_evidence(word: str) -> tuple[list[dict], str]:
    """Return current senses and their numbered evidence in source order."""
    info = attestation(word)
    shown = []
    seen = set()
    for sense in info["senses"]:
        key = (sense["word"], display_gloss(sense))
        if "obsolete" in sense["tags"] or key in seen:
            continue
        shown.append(sense)
        if len(shown) == MAX_JUDGE_SENSES:
            break
        seen.add(key)

    if not shown:
        return [], ""
    lines = []
    if info["lemmas"]:
        lines.append(f'"{word}" is an inflected form of: {", ".join(info["lemmas"])}')
    for number, sense in enumerate(shown, start=1):
        labels = [t for t in sense["tags"] if t in VARIANT_TAGS]
        if sense["synonym_of"]:
            labels.append("synonym of " + ", ".join(sense["synonym_of"]))
        if sense["alt_of"]:
            kind = "alternative spelling of " if all(is_spelling_of(sense["word"], w) for w in sense["alt_of"] if w) else "alternative form of "
            labels.append(kind + ", ".join(w for w in sense["alt_of"] if w))
        label = f" [{'; '.join(labels)}]" if labels else ""
        topics = [c.removeprefix("en:") for c in sense["categories"]][:4]
        topic_text = f" (topics: {', '.join(topics)})" if topics else ""
        lines.append(f'{number}. "{sense["word"]}" (noun){label}: {display_gloss(sense)}{topic_text}')
    return shown, "\n".join(lines)

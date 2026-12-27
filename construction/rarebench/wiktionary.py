"""English Wiktionary (wiktextract extract from kaikki.org) as the attestation authority.

Owner decisions (2026-12-08):
  - An answer is valid only if Wiktionary attests it as an English common noun: a lowercase
    noun entry, directly or as a plural/inflected form of one. Misspelling-only, proper-name-only
    and capitalized-only words are not attested. (A deliberate departure from the outline's
    "an unknown word is not automatically wrong".)
  - A word whose only noun senses are tagged obsolete is rejected; archaic, regional and
    informal words stay valid but are tagged.
  - "Variant-name" senses (archaic, dialectal, informal/colloquial/slang, obsolete, or an
    alternative form / synonym of another word) stay valid but earn no rarity bonus in the
    optimization reward.

The index is built once from the pinned download (see data/reference/wiktionary_manifest.json)
into a git-ignored SQLite file; this module only reads it.
"""

import gzip
import json
import re
import sqlite3
import unicodedata
from functools import lru_cache
from pathlib import Path

from rarebench.paths import PROJECT_ROOT

SNAPSHOT = "wiktextract-enwiktionary-2026-10-01"
SNAPSHOT_DIR = PROJECT_ROOT / ".cache" / "reference" / SNAPSHOT
DOWNLOAD = SNAPSHOT_DIR / "raw-wiktextract-data.jsonl.gz"
INDEX_DB = SNAPSHOT_DIR / "english_nouns.sqlite"
SOURCE = f"English Wiktionary via wiktextract/kaikki.org ({SNAPSHOT})"

# Sense tags that make an answer a variant name (valid, but no rarity bonus).
VARIANT_TAGS = {"archaic", "obsolete", "dialectal", "informal", "colloquial", "slang"}
NOT_ATTESTING_TAGS = {"misspelling"}
MAX_JUDGE_SENSES = 20
MAX_GLOSS_CHARS = 200


# ---------------------------------------------------------------- building the index

def _single_word(text: str) -> bool:
    return text.isascii() and text.isalpha()


def _topical(categories) -> list[str]:
    """Keep topical categories ("en:Mammals"); drop maintenance ones ("English terms with quotations")."""
    names = [c if isinstance(c, str) else c.get("name", "") for c in categories or []]
    return [n for n in names if n.startswith("en:")]


def build_index(download: Path = DOWNLOAD, index_db: Path = INDEX_DB) -> dict:
    """Stream the extract once and keep English single-word noun and proper-name senses."""
    if index_db.exists():
        raise FileExistsError(f"{index_db} exists; delete it to rebuild")
    tmp_db = index_db.with_suffix(".building")
    tmp_db.unlink(missing_ok=True)
    conn = sqlite3.connect(tmp_db)
    conn.execute("""CREATE TABLE senses (
        word TEXT, word_lower TEXT, pos TEXT, entry_index INTEGER, sense_index INTEGER,
        gloss TEXT, tags TEXT, categories TEXT, form_of TEXT, alt_of TEXT, synonym_of TEXT)""")
    conn.execute("CREATE TABLE forms (word TEXT, word_lower TEXT, form TEXT, tags TEXT)")
    stats = {"lines": 0, "english_entries": 0, "kept_entries": 0, "kept_senses": 0}
    entry_index = 0
    with gzip.open(download, "rt", encoding="utf-8") as f:
        for line in f:
            stats["lines"] += 1
            if '"lang_code": "en"' not in line:  # cheap prefilter; checked properly below
                continue
            entry = json.loads(line)
            if entry.get("lang_code") != "en":
                continue
            stats["english_entries"] += 1
            word, pos = entry.get("word", ""), entry.get("pos")
            if pos not in ("noun", "name") or not _single_word(word):
                continue
            entry_index += 1
            stats["kept_entries"] += 1
            for sense_index, sense in enumerate(entry.get("senses") or []):
                synonym_of = [s["word"] for s in sense.get("synonyms") or [] if "synonym-of" in (s.get("tags") or [])]
                conn.execute("INSERT INTO senses VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                    word, word.lower(), pos, entry_index, sense_index,
                    " / ".join(sense.get("glosses") or []),
                    json.dumps(sense.get("tags") or []),
                    json.dumps(_topical(sense.get("categories"))),
                    json.dumps([x.get("word") for x in sense.get("form_of") or []]),
                    json.dumps([x.get("word") for x in sense.get("alt_of") or []]),
                    json.dumps(synonym_of),
                ))
                stats["kept_senses"] += 1
            for form in entry.get("forms") or []:
                if "alternative" in (form.get("tags") or []) and _single_word(form.get("form", "")):
                    conn.execute("INSERT INTO forms VALUES (?,?,?,?)",
                                 (word, word.lower(), form["form"], json.dumps(form["tags"])))
    conn.execute("CREATE INDEX senses_word ON senses (word_lower)")
    conn.execute("CREATE INDEX forms_word ON forms (word_lower)")
    conn.commit()
    conn.close()
    tmp_db.rename(index_db)
    return stats


# ---------------------------------------------------------------- lookups

@lru_cache(maxsize=1)
def _connection() -> sqlite3.Connection:
    if not INDEX_DB.exists():
        raise FileNotFoundError(f"{INDEX_DB} missing; run scripts/build_wiktionary_index.py")
    return sqlite3.connect(f"file:{INDEX_DB}?mode=ro", uri=True, check_same_thread=False)


def senses(word: str) -> list[dict]:
    """All indexed senses whose headword matches `word` case-insensitively."""
    rows = _connection().execute(
        "SELECT word, pos, entry_index, sense_index, gloss, tags, categories, form_of, alt_of, synonym_of "
        "FROM senses WHERE word_lower = ? ORDER BY entry_index, sense_index", (word.lower(),)).fetchall()
    keys = ("word", "pos", "entry_index", "sense_index", "gloss", "tags", "categories", "form_of", "alt_of", "synonym_of")
    result = []
    for row in rows:
        sense = dict(zip(keys, row))
        for key in ("tags", "categories", "form_of", "alt_of", "synonym_of"):
            sense[key] = json.loads(sense[key])
        result.append(sense)
    return result


def _letters(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalpha())


def is_spelling_of(word: str, other: str) -> bool:
    """True for spelling variants rather than different names: same letters ignoring case, spaces
    and hyphens (secretarybird / secretary bird), or at most two letter edits (audad / aoudad)."""
    from rarebench.lexicon import _edit_distance

    a, b = _letters(word), _letters(other)
    return a == b or (min(len(a), len(b)) >= 5 and _edit_distance(a, b) <= 2)


VARIANT_RULE = "variant-v2"  # owner-approved 2026-12-10; variant-v1 tagged spellings and clipped names
_SPELLING_GLOSS = re.compile(r"(alternative|archaic|obsolete|nonstandard)?\s*spelling of")


def _strip_accents(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))


def is_variant_sense(sense: dict) -> bool:
    """Variant name: tagged archaic/dialectal/informal/... or another *name* for something
    (synonym of / alternative form of a differently named word). Not variant names: spelling variants
    (accents ignored: pate / pâté; or glossed "alternative spelling of": donut / doughnut) and the
    one-word form of a multi-word name that contains it (honeydew / honeydew melon)."""
    if VARIANT_TAGS & set(sense["tags"]):
        return True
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
    """Lowercase noun senses of exactly this word, excluding misspelling senses."""
    return [s for s in senses(word)
            if s["pos"] == "noun" and s["word"] == word and not NOT_ATTESTING_TAGS & set(s["tags"])]


def has_own_noun_senses(word: str) -> bool:
    """True if the word has a noun sense of its own, not only "form of" senses (darts: a game; shoes: none)."""
    return any("form-of" not in s["tags"] for s in _common_noun_senses(word))


@lru_cache(maxsize=None)
def attestation(word: str) -> dict:
    """Attestation of a normalized (lowercase) answer as an English common noun.

    status: attested | obsolete_only | misspelling_only | capitalized_only | proper_name_only | absent
    """
    own = _common_noun_senses(word)
    # Inflected forms ("plural of tiger") attest through their lemma.
    lemmas = sorted({lemma for s in own if "form-of" in s["tags"] for lemma in s["form_of"] if lemma})
    lemma_senses = [s for lemma in lemmas for s in _common_noun_senses(lemma) if "form-of" not in s["tags"]]
    meaning_senses = [s for s in own if "form-of" not in s["tags"]] + lemma_senses

    if meaning_senses:
        current = [s for s in meaning_senses if "obsolete" not in s["tags"]]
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
        "all_senses_variant": bool(meaning_senses) and all(is_variant_sense(s) for s in meaning_senses),
        "any_sense_variant": any(is_variant_sense(s) for s in meaning_senses),
        "source": SOURCE,
    }


def spelling_variants(word: str) -> list[str]:
    """Alternative spellings listed on the word's own noun entries (colour -> color)."""
    rows = _connection().execute("SELECT form FROM forms WHERE word_lower = ? AND word = ?", (word.lower(), word)).fetchall()
    return sorted({form for (form,) in rows if form.islower() and form != word})


def display_gloss(sense: dict) -> str:
    """The sense's own definition: wiktextract prefixes subsenses with their parent's gloss."""
    gloss = sense["gloss"].split(" / ")[-1]
    return gloss if len(gloss) <= MAX_GLOSS_CHARS else gloss[:MAX_GLOSS_CHARS - 1] + "…"


def judge_senses(word: str) -> list[dict]:
    """The senses shown to judges, in order: current (non-obsolete) common-noun senses of the word
    or of its lemma, without duplicate definitions. Obsolete senses are left out, so no answer is
    accepted through an obsolete sense alone."""
    shown, seen = [], set()
    for sense in attestation(word)["senses"]:
        key = (sense["word"], display_gloss(sense))
        if "obsolete" in sense["tags"] or key in seen:
            continue
        seen.add(key)
        shown.append(sense)
    return shown[:MAX_JUDGE_SENSES]


def evidence_text(word: str) -> str | None:
    """Numbered senses for the judges, with variant labels and topic tags; None if not attested."""
    info = attestation(word)
    shown = judge_senses(word)
    if not shown:
        return None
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
    return "\n".join(lines)

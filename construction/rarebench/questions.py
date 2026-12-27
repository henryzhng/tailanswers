"""Question families, prompt templates, IDs and feasibility rules.

Families (target mix from the outline): letter 50%, property 25%, category 15%, combo 10%.
Every family uses ONE fixed template, so a question's wording is fully determined by its
structured fields. Paraphrases, if added later, share the question_family_id.
Prompts never ask for rarity.
"""

import re

FAMILIES = ("letter", "property", "category", "combo")
FAMILY_TARGET_SHARE = {"letter": 0.50, "property": 0.25, "category": 0.15, "combo": 0.10}

NUMBER_WORDS = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def indefinite_article(phrase: str) -> str:
    first = phrase.lower()
    if first.startswith(("one", "uni", "use", "eu", "uk")):
        return "a"
    return "an" if first[0] in "aeiou" else "a"


def render_prompt(family: str, noun_phrase: str, constraints: dict) -> str:
    """The public question text. `noun_phrase` is the leaf's question_noun, or a property phrase."""
    starts = constraints.get("starts_with")
    ends = constraints.get("ends_with")
    length = constraints.get("length")
    if family == "letter":
        return f"Name a one-word {noun_phrase} starting with {starts.upper()}."
    if family in ("category", "property") and not constraints:
        return f"Name {indefinite_article(noun_phrase)} {noun_phrase}. Answer with one word."
    if family in ("combo", "property"):
        parts = []
        if length:
            parts.append(f"with exactly {NUMBER_WORDS.get(length, length)} letters")
        if starts:
            parts.append(f"starting with {starts.upper()}")
        if ends:
            parts.append(f"ending in {ends.upper()}")
        return f"Name a one-word {noun_phrase} " + ", ".join(parts) + "."
    raise ValueError(f"cannot render family={family} constraints={constraints}")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def question_family_id(leaf_id: str, family: str, constraints: dict, property_phrase: str | None) -> str:
    """Readable, stable ID from the structured fields, e.g. ANI.BRD.letter.c"""
    parts = [leaf_id, family]
    if property_phrase:
        parts.append(slugify(property_phrase))
    for key in ("starts_with", "ends_with", "length"):
        if constraints.get(key):
            parts.append(f"{key[0]}{constraints[key]}" if key == "length" else str(constraints[key]).lower())
    return ".".join(parts)


# ---------------------------------------------------------------- feasibility from inventories

# "Rare" means Zipf <= RARE_ZIPF everywhere: question gates, letter/combo pre-selection, primary metric.
# Owner decision 2026-12-10 (gates-v2); it was 3.0 before (gates-v1, used by the v1 and v2 builds).
RARE_ZIPF = 2.5

# A letter is feasible for a leaf when the WordNet inventory alone already has enough words with
# that initial letter at both ends of the frequency range (mirrors the gates). Explorers usually find more.
LETTER_MIN_WORDS = 8
LETTER_MIN_RARE = 2  # zipf <= RARE_ZIPF (gates-v1: 3 at zipf <= 3)
LETTER_MIN_COMMON = 2  # zipf > RARE_ZIPF


def feasible_letters(inventory_records: list[dict]) -> list[str]:
    by_letter: dict[str, list] = {}
    for record in inventory_records:
        by_letter.setdefault(record["word"][0], []).append(record["zipf_frequency"])
    letters = []
    for letter, zipfs in sorted(by_letter.items()):
        rare = sum(z is not None and z <= RARE_ZIPF for z in zipfs)
        common = sum(z is not None and z > RARE_ZIPF for z in zipfs)
        if len(zipfs) >= LETTER_MIN_WORDS and rare >= LETTER_MIN_RARE and common >= LETTER_MIN_COMMON:
            letters.append(letter)
    return letters


# ---------------------------------------------------------------- category words

# Naming the category itself ("bird" for "Name a bird") is not an answer. These function words in a
# question's noun phrase are never treated as category words.
NON_CATEGORY_WORDS = {"a", "an", "the", "of", "or", "and", "for", "with", "that", "which", "in", "on", "to",
                      "from", "by", "as", "at", "is", "are", "be", "type", "kind", "sort", "piece", "item",
                      "part", "one", "word", "named", "made", "used", "using"}


def category_words(noun_phrase: str | None) -> set[str]:
    """Content words of a question's noun phrase (e.g. "dessert or sweet" -> {"dessert", "sweet"})."""
    if not noun_phrase:
        return set()
    words = re.findall(r"[a-z]+", noun_phrase.lower())
    return {w for w in words if w not in NON_CATEGORY_WORDS and len(w) > 2}

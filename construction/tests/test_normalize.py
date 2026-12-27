from rarebench.normalize import check_format, constraint_failures


def test_accepts_one_ascii_word_case_insensitively():
    result = check_format("  Tiger \n")
    assert result.ok and result.normalized == "tiger"


def test_rejects_with_recorded_reason_and_no_repair():
    cases = {
        "": "empty",
        "snow leopard": "multiple_words",
        "aye-aye": "hyphen",
        "b52": "digit",
        "café": "non_ascii_letter",
        "tiger.": "punctuation",
        "Tiger, obviously": "multiple_words",
    }
    for raw, reason in cases.items():
        result = check_format(raw)
        assert not result.ok and result.reason == reason and result.normalized is None, raw


def test_constraints():
    assert constraint_failures("takin", {"starts_with": "T"}) == []
    assert constraint_failures("tiger", {"starts_with": "c"}) == ["starts_with"]
    assert constraint_failures("tiger", {"ends_with": "r", "length": 5}) == []
    assert constraint_failures("tigers", {"length": 5}) == ["length"]
    assert constraint_failures("ox", {"min_length": 3, "max_length": 10}) == ["min_length"]
    assert constraint_failures("anything", {}) == []

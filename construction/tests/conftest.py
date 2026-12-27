import pytest

from rarebench.wiktionary import INDEX_DB

# Frequency lookups, attestation and scoring need the local Wiktionary index
# (scripts/build_wiktionary_index.py); tests that use them are skipped without it.
requires_wiktionary = pytest.mark.skipif(not INDEX_DB.exists(), reason="Wiktionary index not built")

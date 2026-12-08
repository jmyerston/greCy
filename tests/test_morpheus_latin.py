"""Morpheus lemmas in Latin letters are rejected (the next step or the form handles the token).

    python -m pytest tests/test_morpheus_latin.py
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import custom_functions as cf  # noqa: E402


@pytest.mark.parametrize("raw", ["Fλαϝιυς", "Nεπος", "Sεξυνδυς", "Cελσυς", "Iυλια", "Flavius"])
def test_latin_letter_lemma_rejected(raw):
    assert cf.MorpheusModel().normalize(raw) is None


@pytest.mark.parametrize("raw, lemma", [("λέγω", "λέγω"), ("ἐρύω2", "ἐρύω"), ("Σωκράτης", "Σωκράτης")])
def test_greek_lemma_kept(raw, lemma):
    assert cf.MorpheusModel().normalize(raw) == lemma

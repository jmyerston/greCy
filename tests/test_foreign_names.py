"""Tests for the foreign-name rule of the proper-noun step (foreign_endings).

    python -m pytest tests/test_foreign_names.py
"""
import sys
from pathlib import Path

import pytest
import spacy
from spacy.tokens import Doc

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import custom_functions as cf  # noqa: E402


@pytest.mark.parametrize("word", ["Θώθ", "Ἐπείφ", "Χοιάκ", "Φαμενώθ", "Ἰσραήλ", "Ἀβραάμ", "Δαυίδ",
                                  "Ἰακώβ", "Ἀβραὰμ", "Μόλοχ", "Ἀτάδ"])
def test_foreign_ending(word):
    assert cf._foreign_ending(word)


@pytest.mark.parametrize("word", ["Σωκράτης", "Ἀθῆναι", "Πλάτων", "Ἁθύρ", "Τῦβι", "Ἄραψ", "Φοῖνιξ",
                                  "Παχών", "Ἀχιλλεῦ", "Δίʼ", "", "Κῦρ’"])
def test_greek_ending(word):
    assert not cf._foreign_ending(word)


@pytest.fixture(scope="module")
def lemmatizer():
    nlp = spacy.blank("grc")
    nlp.add_pipe("grecy_lemmatizer", config={"morpheus": False})
    nlp.initialize()
    return nlp


def lemma(nlp, word, morph="Case=Nom|Gender=Masc|Number=Sing"):
    doc = Doc(nlp.vocab, words=[word], pos=["PROPN"], morphs=[morph])
    return nlp.get_pipe("grecy_lemmatizer")(doc)[0].lemma_


@pytest.mark.parametrize("word,expected", [
    ("Ἀτάδ", "Ἀτάδ"),        # the suffix rules made Ἀτᾶς
    ("Ἀσόμ", "Ἀσόμ"),        # the lookup's ᾄσομαι is a homograph, not a name
    ("Ἀδάδ", "Ἀδάδ"),        # the lookup's ἄδᾳδος likewise
    ("Ἰσαὰκ", "Ἰσαάκ"),      # grave -> acute
    ("Θώθ", "Θώθ"),
    ("Φαμενώθ", "Φαμενώθ"),
])
def test_form_kept(lemmatizer, word, expected):
    assert lemma(lemmatizer, word) == expected


def test_exceptions_still_win(lemmatizer):
    # convention spellings in lemma_exc apply before the rule
    assert lemma(lemmatizer, "Ἱερουσαλήμ", "Case=Gen|Gender=Fem|Number=Sing") == "Ἱεροσόλυμα"
    assert lemma(lemmatizer, "Δαυίδ") == "Δαυείδ"  # ι spelling: surface form of the ει headword


@pytest.mark.parametrize("month", ["Τῦβι", "Παῦνι", "Φαῶφι", "Παχών", "Ἁθύρ", "Μεχείρ", "Μεσορή"])
def test_egyptian_months_self_map(lemmatizer, month):
    assert lemma(lemmatizer, month, "Case=Gen|Gender=Masc|Number=Sing") == month


def test_switch_off(lemmatizer):
    nlp = spacy.blank("grc")
    nlp.add_pipe("grecy_lemmatizer", config={"morpheus": False, "foreign_endings": False})
    nlp.initialize()
    assert lemma(nlp, "Ἀτάδ") != "Ἀτάδ"

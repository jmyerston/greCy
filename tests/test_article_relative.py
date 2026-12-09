"""ὁ / ὅς / ἕ told apart by the tagger's POS and features."""
import sys
from pathlib import Path

import pytest
import spacy
from spacy.tokens import Doc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import custom_functions as cf  # noqa: E402,F401


@pytest.fixture(scope="module")
def nlp():
    nlp = spacy.blank("grc")
    nlp.add_pipe("grecy_lemmatizer", config={"morpheus": False})
    nlp.initialize()
    return nlp


def lemma(nlp, word, pos, morph):
    doc = Doc(nlp.vocab, words=[word], pos=[pos], morphs=[morph])
    return nlp.get_pipe("grecy_lemmatizer")(doc)[0].lemma_


@pytest.mark.parametrize("word,pos,morph,expected", [
    ("οἱ", "DET", "Case=Nom|PronType=Dem", "ὁ"),
    ("οἱ", "PRON", "Case=Dat|PronType=Prs", "ἕ"),       # Herodotus: "to him"
    ("οἱ", "PRON", "Case=Nom|PronType=Prs", "ὁ"),       # οἱ δέ
    ("οἳ", "PRON", "Case=Nom|PronType=Rel", "ὅς"),
    ("οἵ", "PRON", "Case=Nom|PronType=Prs", "ὁ"),       # οἳ μὲν ... οἳ δέ
    ("ὃ", "PRON", "Case=Acc|PronType=Rel", "ὅς"),
    ("τῶν", "PRON", "Case=Gen|PronType=Rel", "ὁ"),      # Herodotean relative: gold ὁ
    ("Ὁ", "DET", "Case=Nom|PronType=Dem", "ὁ"),
    ("ᾧ", "PRON", "Case=Dat|PronType=Rel", "ὅς"),
])
def test_article_relative(nlp, word, pos, morph, expected):
    assert lemma(nlp, word, pos, morph) == expected


def test_other_pos_untouched(nlp):
    assert lemma(nlp, "οὗ", "ADV", "") != "ὁ"
    assert lemma(nlp, "οὗ", "PRON", "Case=Gen|PronType=Prs") != "ὁ"

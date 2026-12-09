"""The lemmatizer passes fallback lemmata through lemma_redirect (the rule file's decisions)."""
import sys
from pathlib import Path

import pytest
import spacy
from spacy.lookups import Lookups
from spacy.tokens import Doc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import custom_functions as cf  # noqa: E402,F401


def make(redirect=None, lookup=None):
    nlp = spacy.blank("grc")
    lem = nlp.add_pipe("grecy_lemmatizer", config={"morpheus": False})
    lk = Lookups()
    for t in ("lemma_index", "lemma_rules", "lemma_rules_groups"):
        lk.add_table(t, {})
    lk.add_table("lemma_lookup", lookup or {})
    lk.add_table("lemma_exc", {"adv": {"μακράν": ["μακράν"]}})
    if redirect is not None:
        lk.add_table("lemma_redirect", redirect)
    lem.initialize(lookups=lk)
    return nlp


def lemma(nlp, word, pos="NOUN"):
    doc = Doc(nlp.vocab, words=[word], pos=[pos], morphs=["Case=Nom|Number=Sing"])
    return nlp.get_pipe("grecy_lemmatizer")(doc)[0].lemma_


def test_fallback_lemma_is_redirected():
    nlp = make({"Ἱερουσαλήμ": "Ἱεροσόλυμα", "νέα": "ναῦς"}, {"νεῶν": "νέα"})
    assert lemma(nlp, "Ἱερουσαλήμ", "PROPN") == "Ἱεροσόλυμα"   # name kept as is, then redirected
    assert lemma(nlp, "νεῶν") == "ναῦς"


def test_grave_becomes_acute():
    assert lemma(make({}), "Μαγδαληνὴ", "PROPN") == "Μαγδαληνή"


def test_exceptions_are_not_redirected():
    assert lemma(make({"μακράν": "μακρός"}), "μακράν", "ADV") == "μακράν"


def test_no_table_no_change():
    assert lemma(make(None), "Ἱερουσαλήμ", "PROPN") == "Ἱερουσαλήμ"


def test_shipped_table_is_found():
    nlp = spacy.blank("grc")
    lem = nlp.add_pipe("grecy_lemmatizer", config={"morpheus": False})
    lem.initialize()
    assert lem.lookups.has_table("lemma_redirect")
    assert lem.redirect("Ἱερουσαλήμ") == "Ἱεροσόλυμα"

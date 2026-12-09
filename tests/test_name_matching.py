"""Exact name matching in the proper-noun step (Dec 8) and the ει headwords of Semitic NT
names.

A known name is never respelled by accent, breathing, diaeresis or itacism alone: only an
ending changed by a suffix rule is matched against the index without diacritics, because
the accent moves with the ending (Φιλίππου -> Φίλιππος).

    python -m pytest tests/test_name_matching.py
"""
import sys
from pathlib import Path

import pytest
import spacy
from spacy.lookups import Lookups
from spacy.tokens import Doc

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import custom_functions as cf  # noqa: E402

INDEX = ["Ἰωάθαμ", "Θάμαρ", "Φίλιππος", "Καϊάφας", "Πυθία", "Βενιαμίν", "Πιλᾶτος", "Μαλήνη", "Ὀνήσιλος"]
RULES = {"gen": [["ου", "οσ"], ["ασ", "α"], ["η", "α"], ["η", "οσ"], ["η", "η"]]}


@pytest.fixture(scope="module")
def names():
    lk = Lookups()
    lk.add_table("lemma_index", {"propn": INDEX})
    lk.add_table("lemma_rules", RULES)
    lk.add_table("lemma_rules_groups", {"propn": [["gen", []]]})
    lk.add_table("lemma_exc", {"propn": {}})
    return cf.NameRules(lk)


@pytest.fixture(scope="module")
def vocab():
    return spacy.blank("grc").vocab


def tok(vocab, word, morph="Case=Nom|Gender=Masc|Number=Sing"):
    return Doc(vocab, words=[word], pos=["PROPN"], morphs=[morph])[0]


@pytest.mark.parametrize("word,morph", [
    ("Ἰωαθάμ", ""),            # was respelled Ἰωάθαμ (accent-insensitive index match)
    ("Θαμάρ", ""),             # was Θάμαρ
    ("Καιάφας", "Case=Nom|Gender=Masc|Number=Sing"),   # was Καϊάφας (diaeresis only)
    ("Βενιαμείν", ""),         # ει is not matched to ι: the lookup table carries that form
    ("Πειλᾶτος", "Case=Nom|Gender=Masc|Number=Sing"),
])
def test_no_respelling(names, vocab, word, morph):
    assert names.lemmatize(tok(vocab, word, morph), word) == word


def test_ending_change_moves_accent(names, vocab):
    t = tok(vocab, "Φιλίππου", "Case=Gen|Gender=Masc|Number=Sing")
    assert names.lemmatize(t, "Φιλίππου") == "Φίλιππος"


def test_dative_iota_subscript(names, vocab):
    # the rule η -> η changes only the iota subscript: allowed, the stem is spelled as in the form
    t = tok(vocab, "Μαλήνῃ", "Case=Dat|Gender=Fem|Number=Sing")
    assert names.lemmatize(t, "Μαλήνῃ") == "Μαλήνη"


@pytest.mark.skipif(spacy.blank("grc")("ἄνθρωπός")[0].norm_ != "ἄνθρωπος",
                    reason="needs spaCy's grc NORM with enclitic accents (spaCy 3f783940f)")
def test_enclitic_second_accent(names, vocab):
    # the form comes from token.norm_ (spaCy grc lex_attrs), capital restored
    assert names.lemmatize(tok(vocab, "Ὀνήσιλός"), "Ὀνήσιλός") == "Ὀνήσιλος"


def test_exact_known_name_kept(names, vocab):
    assert names.lemmatize(tok(vocab, "Βενιαμίν", ""), "Βενιαμίν") == "Βενιαμίν"


def test_place_before_ethnic(names, vocab):
    t = tok(vocab, "Πυθίη", "Case=Nom|Gender=Fem|Number=Sing")
    assert names.lemmatize(t, "Πύθιος") == "Πυθία"


@pytest.fixture(scope="module")
def shipped():
    nlp = spacy.blank("grc")
    nlp.add_pipe("grecy_lemmatizer", config={"morpheus": False})
    nlp.initialize()
    return nlp


@pytest.mark.parametrize("form,lemma", [
    ("Βενιαμίν", "Βενιαμείν"), ("Βενιαμείν", "Βενιαμείν"), ("Ἐλιακίμ", "Ἐλιακείμ"),
    ("Πιλᾶτος", "Πειλᾶτος"), ("Πειλᾶτος", "Πειλᾶτος"), ("Λευί", "Λευεί"), ("Ἀντίπας", "Ἀντείπας"),
])
def test_nt_names_ei(shipped, form, lemma):
    # Semitic NT names: ει headword where attested; the ι spelling is a surface form (Dec 8)
    doc = Doc(shipped.vocab, words=[form], pos=["PROPN"], morphs=["Case=Nom|Gender=Masc|Number=Sing"])
    assert shipped.get_pipe("grecy_lemmatizer")(doc)[0].lemma_ == lemma

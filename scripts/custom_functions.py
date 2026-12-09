"""greCy custom code: the Ancient Greek lemmatizer and its lookup tables.

The lemmatizer follows spaCy's language-specific lemmatizers (spacy/lang/es, el, ca, fr): one
component, registered for Ancient Greek as "grecy_lemmatizer", that subclasses spacy.pipeline.Lemmatizer
and works in "rule" mode. Its tables are the standard spaCy tables, one file per table, named
as in spacy-lookups-data (grc_<table>.json[.gz] in data/lookup_normalization) and registered for
the language "grc", so spacy.lookups.load_lookups("grc", ...) and the lemmatizer's own
initialize() find them:

  lemma_lookup        {form: lemma}                                   form-only lookup
  lemma_index         {"propn": [names]}                              known names
  lemma_exc           {pos: {form: [lemma]}}, pos as lowercase UPOS     "propn": irregular names and
                      the convention spelling of a name (Πυθαγόρης -> Πυθαγόρας); other parts of
                      speech: forms whose lemma depends on the part of speech (ἱερόν: "noun" ->
                      ἱερόν, "adj" -> ἱερός), checked before every other step
  lemma_rules         {rule_set: [[old_suffix, new_suffix], ...]}     as spaCy's Spanish tables
  lemma_rules_groups  {"propn": [[rule_set, [Feat=Val, ...]], ...]}   as spaCy's Spanish tables
  lexeme_norm         {form: norm}                                    for [initialize.lookups]

A form written with iota adscript (papyri: ἱερῶι, τῆι) is read with iota subscript (ἱερῷ, τῇ) first.
For each token, rule_lemmatize() takes lemma_exc[pos][form] if there is one (not PROPN; names
use it in step 3); otherwise, in order:
  1. the lookup lemma (lemma_lookup; the form itself if the form is not in the table);
  2. the Morpheus analysis (ikelos) that best fits the predicted UPOS and morphology, with the
     lookup lemma as tiebreaker and fallback (setting morpheus = false skips this step);
  3. for capitalised PROPN tokens, the suffix rules for names (lemma_rules/lemma_rules_groups
     against lemma_index, with lemma_exc for irregular names).
Mode "lookup" is spaCy's plain lookup lemmatizer on lemma_lookup.
"""
import math as _math
import re as _re
import unicodedata as _ud
from collections import Counter as _Counter, defaultdict as _dd
from pathlib import Path as _Path
from typing import Callable, Optional

import srsly
from spacy.lang.grc import AncientGreek
from spacy.pipeline import Lemmatizer
from spacy.pipeline.lemmatizer import lemmatizer_score
from spacy.tokens import Token
from spacy.util import registry

# ---------------------------------------------------------------------------------------------
# Lookup tables, in the layout of spacy-lookups-data (which has no Ancient Greek tables yet).
# The registration below is what the "spacy_lookups" entry point of spacy-lookups-data does for
# its languages; spacy.util.load_language_data also finds the .json.gz version of a file.
# ---------------------------------------------------------------------------------------------
GRC_LOOKUPS_DIR = _Path(__file__).resolve().parent.parent / "data" / "lookup_normalization"
GRC_TABLES = ["lemma_lookup", "lemma_index", "lemma_exc", "lemma_rules", "lemma_rules_groups",
              "lemma_redirect", "lexeme_norm"]
registry.lookups.register("grc", func={t: str(GRC_LOOKUPS_DIR / f"grc_{t}.json") for t in GRC_TABLES})

_APOS = chr(0x2BC)
_GRAVE, _ACUTE = chr(0x300), chr(0x301)
_RULE_TABLES = ["lemma_lookup", "lemma_index", "lemma_exc", "lemma_rules", "lemma_rules_groups"]


def _fold(s: str) -> str:
    """Drop diacritics and the apostrophe, keep case, fold final sigma (as canonical.fold)."""
    return "".join(c for c in _ud.normalize("NFD", s) if not _ud.combining(c)).replace("ς", "σ").replace(_APOS, "")


def _breathing(s: str) -> str:
    """The breathing marks of a word (smooth U+0313, rough U+0314), in order."""
    return "".join(c for c in _ud.normalize("NFD", s) if c in "̓̔")


_YPOGEGRAMMENI = chr(0x345)


def _subscript(s: str) -> str:
    """Iota adscript as written in papyri and inscriptions -> iota subscript (ἱερῶι -> ἱερῷ,
    τῆι -> τῇ, ἀποδῶι -> ἀποδῷ). η or ω followed by a bare ι always (ηι, ωι are no diphthongs);
    α only when it carries the accent (ᾶι -> ᾷ, άι -> ᾴ), since αι is a diphthong (καί)."""
    if "ι" not in s:
        return s
    d = _ud.normalize("NFD", s)
    out, i = [], 0
    while i < len(d):
        c = d[i]
        j = i + 1
        while j < len(d) and _ud.combining(d[j]):
            j += 1
        marks = d[i + 1:j]
        bare_iota = j < len(d) and d[j] == "ι" and not (j + 1 < len(d) and _ud.combining(d[j + 1]))
        if bare_iota and (c in "ηω" or (c == "α" and any(m in marks for m in (_ACUTE, chr(0x342))))):
            out.append(c + marks + _YPOGEGRAMMENI)
            i = j + 1
            continue
        out.append(d[i:j])
        i = j
    return _ud.normalize("NFC", "".join(out))


def _acute(s: str) -> str:
    return _ud.normalize("NFC", _ud.normalize("NFD", s).replace(_GRAVE, _ACUTE))


def _name_form(token: Token) -> str:
    """A name form as a lemma is written: the token's NORM (spaCy grc lex_attrs: grave -> acute,
    the second accent an enclitic throws back dropped, Ὀνήσιλός τις -> ὀνήσιλος) with the
    capital of the text restored. Where NORM is some other word (a lexeme_norm table entry),
    or spaCy's grc NORM is the plain lowercase form, only grave -> acute applies."""
    text = token.text
    norm = token.norm_
    if norm and norm != text.lower() and _fold(norm) == _fold(text).lower():
        if text[:1].isupper():
            norm = _ud.normalize("NFC", _ud.normalize("NFD", norm)[:1].upper() + _ud.normalize("NFD", norm)[1:])
        return norm
    return _acute(text)


def _units(s: str) -> list:
    """A word as (letter, diacritics) pairs, grave as acute, for comparing spellings."""
    out = []
    for c in _ud.normalize("NFD", s).replace(_GRAVE, _ACUTE):
        if _ud.combining(c) and out:
            out[-1] = (out[-1][0], out[-1][1] + c)
        else:
            out.append((c, ""))
    return [(b, "".join(sorted(m))) for b, m in out]


# A native Greek word ends in a vowel, ν, ρ, ς, ξ or ψ (κ only in οὐκ/ἐκ, which are not names).
_GREEK_FINALS = set("αεηιουωνρσξψ")


def _foreign_ending(s: str) -> bool:
    """True if the word ends in a letter no native Greek word ends in (Ἰσραήλ, Ἀβραάμ, Θώθ):
    an indeclinable foreign name. An elided word (final apostrophe) is not counted."""
    if not s or s[-1] in (_APOS, "\u2019", "'"):
        return False
    last = _fold(s)[-1:].lower()
    return last.isalpha() and last not in _GREEK_FINALS


# ---------------------------------------------------------------------------------------------
# Name step: spaCy's rule lemmatization, as in the Spanish lemmatizer, for proper nouns.
# Differences from spaCy's stock rule_lemmatize:
#   * the form is not lowercased (a name keeps its capital);
#   * every group in lemma_rules_groups["propn"] whose features are all on the token contributes
#     its rules; the longest matching suffix wins, and with backoff shorter suffixes are tried
#     until one gives a known name (Ξέρξου: -ξου -> Ξέρξος unknown, -ου -> Ξέρξης known);
#   * rules work on the form without diacritics, and a form whose ending a rule changed is
#     matched against the index without diacritics (Greek accents move with the ending:
#     Φιλίππου -> Φίλιππος), then mapped back to the name as written in the index; a form or
#     lemma whose ending is unchanged matches a known name only if spelled exactly the same
#     (Ἰωαθάμ is never respelled Ἰωάθαμ: no accent-, breathing- or itacism-lenient matching);
#   * breathings count (breathing="strict"): a correct Ἑλιφάς is not turned into Ἐλίφας
#     ("prefer" only ranks names with the form's breathing first, "ignore" disregards them);
#   * with protect_indeclinable, a token without Case (UD's mark of an indeclinable name, e.g.
#     Ἀβραάμ, Ἰσραήλ) gets no suffix rules;
#   * with foreign_endings, a name ending in a letter no Greek word ends in (anything but a
#     vowel, ν, ρ, ς, ξ, ψ: Θώθ, Ἰακώβ, Δαυίδ) is an indeclinable foreign name: it gets no suffix
#     rules, and keeps its own form unless lemma_exc or the lookup table give another foreign
#     name (Ἱερουσαλήμ -> Ἱεροσόλυμα by lemma_exc; a lookup ᾄσομαι for Ἀσόμ is refused);
#   * a form listed in lemma_exc gets its listed lemma before anything else (indeclinable months
#     such as Φαῶφι map to themselves); the lemma found is itself looked up once in lemma_exc,
#     which gives the convention spelling of a name (Πυθαγόρης -> Πυθαγόρας).
# A capitalised lemma that differs from the form (the lookup table's own name) is kept; a
# lowercase one is used, capitalised, only when the rules find nothing.
# ---------------------------------------------------------------------------------------------
class NameRules:
    def __init__(self, lookups, *, backoff: bool = True, breathing: str = "strict",
                 protect_indeclinable: bool = True, foreign_endings: bool = True,
                 known_names: bool = True):
        self.known_names = known_names
        self.backoff = backoff
        self.foreign_endings = foreign_endings
        self.breathing = breathing
        self.protect_indeclinable = protect_indeclinable
        index = lookups.get_table("lemma_index", {}).get("propn", [])
        folded: dict = {}
        for name in index:  # first spelling of a folded key is the canonical one
            folded.setdefault(_fold(name), []).append(name)
        groups = lookups.get_table("lemma_rules_groups", {}).get("propn", [])
        rules = lookups.get_table("lemma_rules", {})
        self._index = set(index)
        self._folded = folded
        self._groups = [(set(feats), {o: [n for o2, n in rules.get(rs, []) if o2 == o]
                                      for o, _ in rules.get(rs, [])}) for rs, feats in groups]
        self._exc = lookups.get_table("lemma_exc", {}).get("propn", {})

    def settle(self, name: str) -> str:
        """The convention spelling of a name lemma (lemma_exc), or the name itself."""
        v = self._exc.get(name)
        return v[0] if v else name

    def lemmatize(self, token: Token, lemma: str, in_table: bool = False) -> str:
        """The lemma of a capitalised PROPN token, given the lemma found so far (in_table: the
        lookup table had the form, so its lemma is the treebank's, not a fallback's)."""
        if not self._folded:
            return lemma
        string = token.text
        exc = self._exc.get(string) or self._exc.get(_acute(string))
        if exc:  # a listed form wins over the lookup table (indeclinable months, conventions)
            return exc[0]
        if self.known_names and not in_table:
            new = self._fallback_name(token, string, lemma)
            if new:
                return self.settle(new)
        if self.foreign_endings and _foreign_ending(string):
            if lemma and lemma != string and lemma[:1].isupper() and _foreign_ending(lemma):
                return self.settle(lemma)  # the lookup table's own foreign name (Μολόχ -> Μόλοχ)
            known = self.candidates(token, string)  # the index spelling of a known name, no rules
            return self.settle(known[0] if known else _name_form(token))
        if lemma and lemma[:1].isupper() and lemma != string:
            return self.settle(lemma)
        new = self.candidates(token, lemma)
        if new:
            return self.settle(new[0])
        if lemma and lemma[:1].islower():
            return lemma[:1].upper() + lemma[1:]
        if _GRAVE in _ud.normalize("NFD", lemma or string):
            # an unknown name stays as it is, but a lemma takes no grave (Ἰσμαὴλ -> Ἰσμαήλ)
            return _acute(lemma or string)
        return lemma

    def _fallback_name(self, token: Token, string: str, lemma: str):
        """Dec 8 rules for a name the lookup table does not have (Morpheus or nothing gave the
        lemma; known_names=True): (1) a form that is itself a known name, spelled exactly so, stays
        as it is when it is indeclinable (no Case, foreign ending: Βενιαμίν) or when neither an ending
        nor Morpheus turns it into another known name (an Ionic Παυσανίης still goes to Παυσανίας); (2) a feminine token goes to a
        known place in -α/-η rather than to a masculine ethnic or adjective (Πυθίη -> Πυθία, not
        Πύθιος; Ἰουδαίας -> Ἰουδαία, not Ἰουδαῖος). A name is never respelled by accent,
        breathing or diaeresis alone."""
        form = _name_form(token)
        if form in self._index:
            indeclinable = ((self.protect_indeclinable and not token.morph.get("Case"))
                            or (self.foreign_endings and _foreign_ending(string)))
            if indeclinable:
                return form
            other = [c for c in self._apply_rules(string, token) if c != form]
            if lemma and lemma != string and lemma in self._index:
                other.append(lemma)  # Morpheus's known name wins (Παυσανίης -> Παυσανίας)
            if not other:  # no ending turns it into another known name (Λυδίη -> Λυδία)
                return form
        if lemma and lemma[:1].isupper() and lemma != string and lemma not in self._index:
            if "Fem" in token.morph.get("Gender"):
                cands = [c for c in self._apply_rules(string, token) if c != lemma]
                fem = [c for c in cands if _fold(c)[-1:] in ("α", "η")]
                if fem and _fold(lemma)[-1:] not in ("α", "η"):
                    return fem[0]
        return None

    def candidates(self, token: Token, lemma: str) -> list:
        """Candidate lemmas, best first; empty if nothing is known about this name."""
        string = token.text
        unlemmatized = lemma in (string, "")
        exc = self._exc.get(string) or self._exc.get(_acute(string))
        if exc:
            return list(exc)
        if unlemmatized and _name_form(token) in self._index:  # an attested spelling stays (Αἰάκης)
            return [_name_form(token)]
        if self.protect_indeclinable and not token.morph.get("Case"):
            return []  # indeclinable: no Greek endings
        if self.foreign_endings and _foreign_ending(string):
            return []  # foreign name: no Greek endings
        return self._apply_rules(string, token)

    def _name(self, key: str, form: str):
        """The known name for a diacritic-free key, chosen by the breathing of the form. Spelling
        is never relaxed: variant spellings (ει for ι) are surface forms in the lookup table."""
        names = self._folded.get(key)
        if not names or self.breathing == "ignore":
            return names[0] if names else None
        b = _breathing(form)
        same = [n for n in names if _breathing(n) == b]
        if same:
            return same[0]
        if self.breathing == "strict" and b:
            # a name written without breathing in the index may still be used
            bare = [n for n in names if not _breathing(n)]
            return bare[0] if bare else None
        return names[0]

    def _apply_rules(self, string: str, token: Token) -> list:
        """Names from the suffix rules. A changed ending is matched against the index without
        diacritics, because the accent moves with the ending (Φιλίππου -> Φίλιππος, Περικλέους ->
        Περικλῆς). A rule whose output differs from the form only in diacritics (the dative
        Μαλήνῃ -> Μαλήνη) gives a name only if the stem before the ending is spelled exactly as
        in the form; the form itself counts only when spelled exactly as a known name."""
        a = _fold(string)
        feats = set(str(f) for f in token.morph)
        groups = [rules for need, rules in self._groups if need <= feats]
        cands, same_j = [], {}
        for j in range(len(a)):  # longest matching suffix first
            for rules in groups:
                for new in rules.get(a[j:], ()):
                    c = a[:j] + new
                    if c == a:
                        same_j.setdefault(c, j)
                    else:
                        cands.append(c)
            found = cands + [c for c in same_j if self._same_stem(c, token, same_j[c])]
            if found and (not self.backoff or any(self._name(c, string) for c in found)):
                break
        out = [n for n in (self._name(c, string) for c in dict.fromkeys(cands)) if n]
        for c, j in same_j.items():
            n = self._same_stem(c, token, j)
            if n and n not in out:
                out.append(n)
        form = _name_form(token)
        if form in self._index and form not in out:
            out.append(form)
        return out

    def _same_stem(self, key: str, token: Token, j: int):
        """The known name for key if its first j letters carry the form's own diacritics."""
        n = self._name(key, token.text)
        if n and _units(n)[:j] == _units(_name_form(token))[:j]:
            return n
        return None

# ---------------------------------------------------------------------------------------------
# Morpheus step. For each token it picks, among the analyses of the pure-Python Morpheus port
# (ikelos), the one that best fits the predicted UPOS/morphology, and maps its lemma to the
# treebank's conventions. Tables are learned from the gold training docs in initialize().
# ---------------------------------------------------------------------------------------------
_DIGITS = _re.compile(r"\d+$")
# Morpheus lemmas written in Latin letters (Flavius -> "Fλαϝιυς", Nepos -> "Nεπος": ~151 English/Latin
# lemmas in its lemma list) are rejected, so the next step or the form handles the token (Dec 8)
_LATIN = _re.compile(r"[A-Za-z\u00C0-\u024F]")
# Morpheus analysis field -> UD attributes whose joint value it is compared with
_GROUPS = {
    "pos": ("UPOS", "VerbForm"),
    "tense": ("Tense", "Aspect"),
    "mood": ("Mood", "VerbForm"),
    "voice": ("Voice",),
    "gender": ("Gender",),
    "case": ("Case",),
    "number": ("Number",),
    "person": ("Person",),
    "degree": ("Degree",),
}
_SKIP_POS = {"PUNCT", "NUM", "SYM", "X"}
# used only before initialize() has learned the compatibility tables
_DEFAULT_POS = {u: {"noun", "indeclinable"} for u in ("NOUN", "ADJ", "PROPN", "PRON", "DET")}
_DEFAULT_POS.update({u: {"verb", "participle"} for u in ("VERB", "AUX")})
_DEFAULT_POS.update({u: {"indeclinable"} for u in ("ADV", "ADP", "CCONJ", "SCONJ", "PART", "INTJ")})


def _key(s: str) -> str:
    """Comparison key for lemmata: no diacritics, lowercase, final sigma folded."""
    return _fold(_ud.normalize("NFC", s)).lower()


def _ud_values(pos: str, morph) -> dict[str, str]:
    feats = morph.to_dict() if hasattr(morph, "to_dict") else dict(morph)
    feats["UPOS"] = pos
    return {g: "|".join(f"{k}={feats[k]}" for k in keys if feats.get(k)) for g, keys in _GROUPS.items()}


def _morpheus_values(a) -> dict[str, str]:
    return {g: (a.pos if g == "pos" else a.features.get(g, "")) for g in _GROUPS}


def _strip_accents(s: str) -> str:
    return _ud.normalize("NFC", "".join(c for c in _ud.normalize("NFD", s)
                                        if c not in "́̀͂"))


class MorpheusModel:
    """Morpheus step of the lemmatizer: picks the Morpheus analysis that best fits the predicted
    UPOS and morphology. The lookup lemma is kept when Morpheus has no analysis, and breaks ties.
    The learned tables are saved with the lemmatizer (morpheus/tables.msgpack); Morpheus's own
    data ships in the ikelos wheel.
    """

    TABLES = ("compat", "marg", "conventions", "known", "form_prior", "lemma_freq")

    def __init__(self, *, min_convention_forms: int = 3, use_lookup_tiebreak: bool = True,
                 lookup_weight: float = 2.0, prior_weight: float = 1.0, trust_seen_lookup: bool = True):
        self.trust_seen_lookup = trust_seen_lookup
        self.min_convention_forms = min_convention_forms
        self.use_lookup_tiebreak = use_lookup_tiebreak
        self.lookup_weight = lookup_weight
        self.prior_weight = prior_weight
        self.compat: dict = {}       # group -> morpheus value -> ud value -> count
        self.marg: dict = {}         # group -> ud value -> count
        self.conventions: dict = {}  # Morpheus lemma -> treebank lemma (εἶπον -> λέγω)
        self.known: dict = {}        # _key(lemma) -> spelling, for unambiguous keys only
        self.form_prior: dict = {}   # form and form\tUPOS -> {lemma: count} (training data)
        self.lemma_freq: dict = {}   # lemma -> count (training data)
        self._analyze = None

    # ------------------------------------------------------------------ morpheus access
    def analyses(self, text: str):
        if self._analyze is None:
            try:
                from ikelos import analyze
            except ImportError as e:  # pragma: no cover
                raise ImportError("the Morpheus step of the lemmatizer needs ikelos (or set morpheus = false): pip install ikelos") from e
            self._analyze = analyze
        return self._analyze(text)

    def _respell(self, lemma: str) -> str:
        if lemma in self.lemma_freq:
            return lemma
        return self.known.get(_key(lemma), lemma)

    def _join(self, lemma: str, fallback: str) -> str | None:
        """'σύν-λέγω' -> 'συλλέγω' if the joined form matches a known lemma (or the fallback)."""
        *prefixes, verb = lemma.split("-")
        joined = "".join(_strip_accents(p) for p in prefixes) + verb
        k = _key(joined)
        if fallback and _key(fallback) == k:
            return fallback
        if k in self.known:
            return self.known[k]
        # sound changes are not modelled: accept the fallback when it ends with the verb
        if fallback and _key(fallback).endswith(_key(verb)[1:]) and _key(fallback)[:2] == _key(prefixes[0])[:2]:
            return fallback
        return None

    def normalize(self, raw: str, fallback: str = "") -> str | None:
        lemma = _DIGITS.sub("", _ud.normalize("NFC", raw))
        if _LATIN.search(lemma):
            return None
        if lemma.endswith("-πλ"):
            lemma = lemma[:-3]
        if "-" in lemma:
            lemma = self._join(lemma, fallback)
            if lemma is None:
                return None
        lemma = self.conventions.get(lemma, lemma)
        return self._respell(lemma)

    # ------------------------------------------------------------------ scoring
    def _logp(self, group: str, mval: str, uval: str) -> float:
        row = self.compat.get(group, {}).get(mval)
        marg = self.marg.get(group, {})
        n_all = sum(marg.values()) if marg else 0
        p_u = (marg.get(uval, 0) + 0.5) / (n_all + 0.5 * (len(marg) + 1))
        if not row:
            return _math.log(p_u)
        return _math.log((row.get(uval, 0) + p_u) / (sum(row.values()) + 1.0))

    def _score_analysis(self, a, uvals: dict[str, str]) -> float:
        mvals = _morpheus_values(a)
        return sum(self._logp(g, mvals[g], uvals[g]) for g in _GROUPS)

    def choose(self, text: str, pos: str, morph, current: str) -> str | None:
        anals = self.analyses(text)
        if not anals:
            return None
        uvals = _ud_values(pos, morph)
        cur_key = _key(current) if current else None
        best: dict[str, float] = {}
        for a in anals:
            lemma = self.normalize(a.lemma, current)
            if lemma is None:
                continue
            if cur_key and _key(lemma) == cur_key:
                lemma = current  # same lemma: keep the table's spelling (μιμνῄσκω, Ὅμηρος)
            s = self._score_analysis(a, uvals) if self.compat else float(a.pos in _DEFAULT_POS.get(pos, ()))
            if s > best.get(lemma, -_math.inf):
                best[lemma] = s
        if not best:
            return None
        prior = (self.form_prior.get(f"{text}\t{uvals['pos']}") or self.form_prior.get(text)
                 or self.form_prior.get(text.lower()) or {})
        if current and current not in best and self.trust_seen_lookup and prior:
            # a form seen in training whose table lemma Morpheus does not know: a treebank
            # convention (μᾶλλον -> μάλα, εἰπεῖν -> λέγω), keep the table
            return None
        n_prior = sum(prior.values())

        def total(lemma):
            s = best[lemma]
            if self.use_lookup_tiebreak and current and lemma == current:
                s += self.lookup_weight
            if n_prior:
                s += self.prior_weight * _math.log((prior.get(lemma, 0) + 0.1) / (n_prior + 0.1))
            return (s, self.lemma_freq.get(lemma, 0))

        return max(best, key=total)  # dict order = Morpheus order on full ties

    # ------------------------------------------------------------------ training
    def initialize(self, get_examples=None, *, nlp=None, lookups=None):
        """Learn the tables from the gold docs of the training corpus (``get_examples``).

        Known lemma spellings also come from the lookup lemmatizer's table, when the pipeline has
        one (spaCy's own ``lemmatizer``, e.g. in lookup mode) or one is passed as ``lookups``.
        """
        if get_examples is None:
            return
        tokens = []
        for eg in get_examples():
            for t in eg.reference:
                if t.lemma_ and t.pos_ not in _SKIP_POS and any(c.isalpha() for c in t.text):
                    tokens.append((_ud.normalize("NFC", t.text), _ud.normalize("NFC", t.lemma_),
                                   _ud_values(t.pos_, t.morph)))
        lemma_freq = _Counter(g for _, g, _ in tokens)
        form_prior: dict = _dd(_Counter)
        for w, g, uvals in tokens:
            form_prior[w][g] += 1
            form_prior[f"{w}\t{uvals['pos']}"][g] += 1  # same form, same UPOS/VerbForm
        self.lemma_freq = dict(lemma_freq)
        self.form_prior = {w: dict(c) for w, c in form_prior.items()}

        # known spellings: training lemmata first, then the lookup table's lemmata
        spellings: dict = _dd(_Counter)
        for g, c in lemma_freq.items():
            spellings[_key(g)][g] += c * 1000
        table = None
        if lookups is not None:
            table = lookups.get_table("lemma_lookup")
        elif nlp is not None and "lemmatizer" in nlp.pipe_names:
            lk = getattr(nlp.get_pipe("lemmatizer"), "lookups", None)
            if lk is not None and lk.has_table("lemma_lookup"):
                table = lk.get_table("lemma_lookup")
        if table is not None:
            for v in set(table.values()):
                spellings[_key(v)][v] += 1
        self.known = {}
        for k, c in spellings.items():
            (top, n1), *rest = c.most_common(2)
            if not rest or n1 >= 1000 > rest[0][1] or n1 > 10 * rest[0][1]:
                self.known[k] = top

        # conventions: Morpheus lemma -> gold lemma over >= min_convention_forms distinct forms
        types = {(w, g) for w, g, _ in tokens}
        cache = {}
        pairs: dict = _dd(set)
        self_forms: _Counter = _Counter()
        self.conventions = {}
        for w, g in types:
            if w not in cache:
                cache[w] = self.analyses(w)
            lemmata = {x for x in (self.normalize(a.lemma, g) for a in cache[w]) if x}
            if not lemmata or _key(g) in {_key(x) for x in lemmata}:
                for x in lemmata:
                    self_forms[x] += _key(x) == _key(g)
                continue
            for x in lemmata:
                pairs[(x, g)].add(w)
        best_conv: dict = {}
        for (x, g), ws in pairs.items():
            if len(ws) >= self.min_convention_forms and len(ws) > self_forms[x]:
                if len(ws) > len(pairs.get((x, best_conv.get(x)), ())):
                    best_conv[x] = g
        self.conventions = best_conv

        # compatibility counts from the analyses whose lemma is the gold lemma
        compat = {g: _dd(_Counter) for g in _GROUPS}
        marg = {g: _Counter() for g in _GROUPS}
        for w, g, uvals in tokens:
            good = [a for a in cache[w] if (lambda x: x and _key(x) == _key(g))(self.normalize(a.lemma, g))]
            for grp in _GROUPS:
                marg[grp][uvals[grp]] += 1
            if not good:
                continue
            wt = 1.0 / len(good)
            for a in good:
                mv = _morpheus_values(a)
                for grp in _GROUPS:
                    compat[grp][mv[grp]][uvals[grp]] += wt
        self.compat = {g: {m: dict(c) for m, c in rows.items()} for g, rows in compat.items()}
        self.marg = {g: dict(c) for g, c in marg.items()}

    # ------------------------------------------------------------------ serialization
    def _state(self):
        return {k: getattr(self, k) for k in self.TABLES}

    def _load(self, d):
        for k in self.TABLES:
            setattr(self, k, d.get(k, {}))
        return self

    def to_bytes(self, *, exclude=tuple()):
        return srsly.msgpack_dumps(self._state())

    def from_bytes(self, data, *, exclude=tuple()):
        return self._load(srsly.msgpack_loads(data))

    def to_disk(self, path, *, exclude=tuple()):
        path = _Path(path)
        path.mkdir(parents=True, exist_ok=True)
        srsly.write_msgpack(path / "tables.msgpack", self._state())

    def from_disk(self, path, *, exclude=tuple()):
        return self._load(srsly.read_msgpack(_Path(path) / "tables.msgpack"))




# ---------------------------------------------------------------------------------------------
# The lemmatizer
# ---------------------------------------------------------------------------------------------
# Article, relative and the dative οἱ: one spelling, several lemmata, which the tagger's
# features tell apart (the PROIEL gold convention). Forms in τ- and the unaccented ὁ ἡ οἱ αἱ are
# the article (ὁ), also where Herodotus uses them as relatives; the accented ὅ ἥ οἵ αἵ ἅ are the
# relative ὅς when the tagger says PronType=Rel and the article/demonstrative ὁ otherwise
# (οἳ μὲν ... οἳ δέ); οἱ as a dative pronoun is ἕ ("to him"). Other relative forms (οὗ, ᾧ, ἧς ...)
# become ὅς only when tagged PronType=Rel. Only DET and PRON tokens.
_ARTICLE = frozenset("ὁ ἡ τό τοῦ τῆς τῷ τῇ τόν τήν οἱ αἱ τά τῶν τοῖς ταῖς τούς τάς τώ τοῖν ταῖν "
                     "τοῖσι τῇσι τῆσι".split())
_REL_OR_DEM = frozenset("ὅ ἥ οἵ αἵ ἅ".split())
_RELATIVE = frozenset("ὅς οὗ ἧς ᾧ ᾗ ὅν ἥν ὧν οἷς αἷς οὕς ἅς οἷσι ᾗσι ᾗς".split())


def _article_or_relative(text: str, token) -> Optional[str]:
    if token.pos_ not in ("DET", "PRON"):
        return None
    f = _ud.normalize("NFC", _ud.normalize("NFD", text).replace(_GRAVE, _ACUTE)).lower()
    if f not in _ARTICLE and f not in _REL_OR_DEM and f not in _RELATIVE:
        return None
    rel = "Rel" in token.morph.get("PronType")
    if f == "οἱ" and token.pos_ == "PRON" and "Dat" in token.morph.get("Case"):
        return "ἕ"
    if f.startswith("τ"):
        return "ὁ"
    if rel:
        return "ὅς"
    if f in _ARTICLE or f in _REL_OR_DEM:
        return "ὁ"
    return None


class AncientGreekLemmatizer(Lemmatizer):
    """Ancient Greek lemmatizer: spaCy's Lemmatizer, mode "rule", with the steps described at
    the top of this file (lookup, Morpheus, names)."""

    def __init__(self, vocab, model=None, name: str = "grecy_lemmatizer", *, mode: str = "rule",
                 overwrite: bool = False, scorer: Optional[Callable] = lemmatizer_score,
                 morpheus: bool = True, min_convention_forms: int = 3,
                 use_lookup_tiebreak: bool = True, lookup_weight: float = 2.0,
                 prior_weight: float = 1.0, trust_seen_lookup: bool = True,
                 backoff: bool = True, breathing: str = "strict",
                 protect_indeclinable: bool = True, foreign_endings: bool = True):
        super().__init__(vocab, model, name, mode=mode, overwrite=overwrite, scorer=scorer)
        self.morpheus = morpheus
        self._morpheus = MorpheusModel(min_convention_forms=min_convention_forms,
                                       use_lookup_tiebreak=use_lookup_tiebreak,
                                       lookup_weight=lookup_weight, prior_weight=prior_weight,
                                       trust_seen_lookup=trust_seen_lookup)
        self._name_cfg = {"backoff": backoff, "breathing": breathing,
                          "protect_indeclinable": protect_indeclinable,
                          "foreign_endings": foreign_endings}
        self._names = None

    @classmethod
    def get_lookups_config(cls, mode: str):
        if mode == "rule":
            return (_RULE_TABLES, ["lemma_redirect"])
        return super().get_lookups_config(mode)

    def _reset(self):
        self.cache = {}
        self._names = None

    @property
    def names(self) -> NameRules:
        if self._names is None:
            self._names = NameRules(self.lookups, **self._name_cfg)
        return self._names

    def rule_lemmatize(self, token: Token) -> list:
        cache_key = (token.orth, token.pos, token.morph.key)
        if cache_key in self.cache:
            return self.cache[cache_key]
        text = _subscript(token.text)  # papyrus spelling: ἱερῶι is looked up as ἱερῷ
        pos = token.pos_.lower()
        art = _article_or_relative(text, token)
        if art:
            self.cache[cache_key] = [art]
            return [art]
        if pos != "propn":
            # lemma_exc is keyed by part of speech, as in spaCy's rule lemmatizers: a form whose
            # lemma depends on its part of speech (ἱερόν: NOUN -> ἱερόν, ADJ -> ἱερός) is settled here
            exc = self.lookups.get_table("lemma_exc", {}).get(pos, {}).get(text)
            if exc:
                self.cache[cache_key] = [exc[0]]
                return [exc[0]]
        table = self.lookups.get_table("lemma_lookup", {})
        in_table = text in table
        if text == token.text:
            lemma = self.lookup_lemmatize(token)[0]
        else:
            lemma = table.get(text, text)
        if self.morpheus and token.pos_ not in _SKIP_POS and any(c.isalpha() for c in text):
            new = self._morpheus.choose(text, token.pos_, token.morph, lemma)
            if new:
                lemma = new
        if token.pos_ == "PROPN" and text[:1].isupper():
            lemma = self.names.lemmatize(token, lemma, in_table=in_table)
        lemma = self.redirect(lemma)
        self.cache[cache_key] = [lemma]
        return [lemma]

    def redirect(self, lemma: str) -> str:
        """The lemma greCy-tools' rule file decides for a lemma that Morpheus, the name rules or a
        table lemma outside the policy produced (lemma_redirect, built by greCy-tools'
        lemma_lookup/grecy_tables/build_lemma_redirect.py: νέα -> ναῦς, Ἱερουσαλήμ -> Ἱεροσόλυμα,
        Δαυείδ -> Δαυίδ, ἀμείνων -> ἀγαθός); a grave accent becomes acute (never in a lemma)."""
        if _GRAVE in _ud.normalize("NFD", lemma):
            lemma = _ud.normalize("NFC", _ud.normalize("NFD", lemma).replace(_GRAVE, _ACUTE))
        red = self.lookups.get_table("lemma_redirect", {}) if self.lookups.has_table("lemma_redirect") else {}
        return red.get(lemma, lemma)

    def initialize(self, get_examples=None, *, nlp=None, lookups=None):
        """Load the tables (from the "grc" lookups when ``lookups`` is None, as spaCy does) and
        learn the Morpheus tables from the gold training docs."""
        super().initialize(get_examples, nlp=nlp, lookups=lookups)
        self._reset()
        if self.mode == "rule" and self.morpheus:
            self._morpheus.initialize(get_examples, lookups=self.lookups)

    # serialization: spaCy's (vocab, lookups) plus the learned Morpheus tables
    def to_disk(self, path, *, exclude=tuple()):
        super().to_disk(path, exclude=exclude)
        if "morpheus" not in exclude:
            self._morpheus.to_disk(_Path(path) / "morpheus")

    def from_disk(self, path, *, exclude=tuple()):
        super().from_disk(path, exclude=exclude)
        p = _Path(path) / "morpheus"
        if "morpheus" not in exclude and p.exists():
            self._morpheus.from_disk(p)
        self._reset()
        return self

    def to_bytes(self, *, exclude=tuple()):
        return srsly.msgpack_dumps({"lemmatizer": super().to_bytes(exclude=exclude),
                                    "morpheus": self._morpheus.to_bytes()})

    def from_bytes(self, bytes_data, *, exclude=tuple()):
        data = srsly.msgpack_loads(bytes_data)
        super().from_bytes(data["lemmatizer"], exclude=exclude)
        self._morpheus.from_bytes(data["morpheus"])
        self._reset()
        return self


@AncientGreek.factory(
    "grecy_lemmatizer",
    assigns=["token.lemma"],
    default_config={
        "model": None, "mode": "rule", "overwrite": False,
        "scorer": {"@scorers": "spacy.lemmatizer_scorer.v1"},
        "morpheus": True, "min_convention_forms": 3, "use_lookup_tiebreak": True,
        "lookup_weight": 2.0, "prior_weight": 1.0, "trust_seen_lookup": True,
        "backoff": True, "breathing": "strict", "protect_indeclinable": True,
        "foreign_endings": True,
    },
    default_score_weights={"lemma_acc": 1.0},
)
def make_lemmatizer(nlp, model, name: str, mode: str, overwrite: bool, scorer: Optional[Callable],
                    morpheus: bool, min_convention_forms: int, use_lookup_tiebreak: bool,
                    lookup_weight: float, prior_weight: float, trust_seen_lookup: bool,
                    backoff: bool, breathing: str, protect_indeclinable: bool,
                    foreign_endings: bool):
    return AncientGreekLemmatizer(
        nlp.vocab, model, name, mode=mode, overwrite=overwrite, scorer=scorer, morpheus=morpheus,
        min_convention_forms=min_convention_forms, use_lookup_tiebreak=use_lookup_tiebreak,
        lookup_weight=lookup_weight, prior_weight=prior_weight,
        trust_seen_lookup=trust_seen_lookup, backoff=backoff, breathing=breathing,
        protect_indeclinable=protect_indeclinable, foreign_endings=foreign_endings)

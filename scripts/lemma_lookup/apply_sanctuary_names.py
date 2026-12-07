"""Person vs sanctuary: the part of speech decides (ruling, Dec 7).

    python scripts/lemma_lookup/apply_sanctuary_names.py

A personal name in -ιος/-ειος/-αιος shares its singular genitive, dative and accusative with the
neuter sanctuary of a god (Ἀπολλωνίου: of Apollonios / of the Apollonion). The lookup table gives
the man (used for PROPN and any other tag), and lemma_exc "noun" gives the sanctuary. The tagger
tags a capitalised sanctuary PROPN as well, so such tokens get the man. Idempotent.
Forms: those of the table whose letters (diacritics ignored) are the stem + ου, ῳ, ω, ον.
"""
import json
import sys
import unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_tables import dumps  # noqa: E402

DATA = ROOT / "data" / "lookup_normalization"
# man, sanctuary
PAIRS = [("Ἀπολλώνιος", "Ἀπολλώνιον"), ("Ἡράκλειος", "Ἡράκλειον"), ("Ἀρτεμίσιος", "Ἀρτεμίσιον"),
         ("Λύκειος", "Λύκειον"), ("Ποσειδώνιος", "Ποσειδώνιον"), ("Διονύσιος", "Διονύσιον"),
         ("Ἀφροδίσιος", "Ἀφροδίσιον"), ("Ἑρμαῖος", "Ἑρμαῖον"), ("Ἀθήναιος", "Ἀθήναιον"),
         ("Νεμέσιος", "Νεμέσιον"), ("Πάνιος", "Πάνιον")]
# forms whose table lemma is another word keep it: the name Ἑρμαΐας (gen. Ἑρμαίου), Ἕρμαιος;
# forms of the ethnic Ἀθηναῖος (Ἀθηναίου, Ἀθηναίῳ, Ἀθηναῖον) are left out altogether
KEEP_LOOKUP = {"Ἑρμαΐας", "Ἕρμαιος"}
SKIP_LEMMAS = {"Ἀθηναῖος"}
SKIP_FORMS = {"Ἕρμαιον"}


def fold(s):
    return "".join(c for c in ud.normalize("NFD", s) if not ud.combining(c)).lower()


def main():
    lookup = json.loads((DATA / "grc_lemma_lookup.json").read_text(encoding="utf-8"))
    exc = json.loads((DATA / "grc_lemma_exc.json").read_text(encoding="utf-8"))
    by_fold = {}
    for k in lookup:
        if k[:1].isupper():
            by_fold.setdefault(fold(k), []).append(k)
    n_lookup = n_exc = 0
    for man, sanctuary in PAIRS:
        stem = fold(sanctuary)[:-2]
        forms = sorted({f for end in ("ου", "ω", "ον") for f in by_fold.get(stem + end, [])
                        if lookup[f] not in SKIP_LEMMAS} - SKIP_FORMS)
        for f in forms:
            if lookup[f] not in KEEP_LOOKUP and lookup[f] != man:
                lookup[f] = man
                n_lookup += 1
            if exc["noun"].get(f) != [sanctuary]:
                exc["noun"][f] = [sanctuary]
                n_exc += 1
        print(man, sanctuary, " ".join(forms))
    (DATA / "grc_lemma_lookup.json").write_text(dumps(dict(sorted(lookup.items()))) + "\n", encoding="utf-8")
    (DATA / "grc_lemma_exc.json").write_text(dumps(exc) + "\n", encoding="utf-8")
    print(f"lookup -> man: {n_lookup}; lemma_exc noun -> sanctuary: {n_exc}")


if __name__ == "__main__":
    main()

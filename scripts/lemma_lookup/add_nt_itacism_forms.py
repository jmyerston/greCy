"""Surface forms with itacistic ει for NT Semitic names whose headword is spelled with ι (Nestle-Aland
convention; ruling, 8 Dec 2026). For each headword, the ι positions written ει in the PROIEL/NT text
(Πειλᾶτος, Ἡλείας, Λευεί, Νεφθαλείμ) are found by aligning gold forms with their lemma; every lookup
form of the headword then gets an ει variant pointing to the ι headword (Πιλάτῳ -> Πειλάτῳ). Endings
(Μωϋσεῖ, Ἰωάννει) are not itacism and are skipped. Only adds keys that are not in the table.

    python scripts/lemma_lookup/add_nt_itacism_forms.py
"""
import collections
import json
import sys
import unicodedata as ud
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_validator_remaps as A  # noqa: E402
from format_tables import dumps  # noqa: E402

SKIP = {"Μωϋσῆς", "Ἰωάννης", "Δεκάπολις", "Ἱεράπολις"}  # dative -ει: an ending, not itacism


def bases(s):
    """NFD string split into (base letter, combining marks) units."""
    out = []
    for c in ud.normalize("NFD", s):
        if ud.combining(c) and out:
            out[-1][1] += c
        else:
            out.append([c, ""])
    return out


def plain(s):
    return "".join(b.lower() for b, _ in bases(s))


def ei_positions(form, lemma):
    """Indexes (in the ι-spelling) of ι that the form writes ει, if form and lemma align."""
    f, l = plain(form), plain(lemma)
    pos, i, j = set(), 0, 0
    while i < len(f) and j < len(l):
        if f[i:i + 2] == "ει" and l[j] == "ι":
            pos.add(j); i += 2; j += 1
        elif f[i] == l[j]:
            i += 1; j += 1
        else:
            break
    return pos


def variant(word, pos):
    us = bases(word)
    out, changed = [], False
    for k, (b, m) in enumerate(us):
        if k in pos and b.lower() == "ι":
            out.append("ε" + b + m.replace("̈", ""))  # diaeresis goes with the ε
            changed = True
        else:
            out.append(b + m)
    return ud.normalize("NFC", "".join(out)) if changed else None


def main():
    positions = collections.defaultdict(set)
    for f in sorted(A.GOLD.glob("*.conllu")):
        for line in f.read_text(encoding="utf-8").split("\n"):
            c = line.split("\t")
            nt = len(c) == 10 and "Ref=" in c[9] and c[9].split("Ref=")[1][:1].isalpha()  # NT refs: MATT_1.1
            if len(c) == 10 and c[0].isdigit() and c[3] == "PROPN" and c[2] not in SKIP and nt:
                if "ει" in plain(c[1]) and "ει" not in plain(c[2]):
                    positions[c[2]] |= ei_positions(c[1], c[2])
    p = A.TABLES / "grc_lemma_lookup.json"
    t = json.loads(p.read_text(encoding="utf-8"))
    by_lemma = collections.defaultdict(list)
    for k, v in t.items():
        if v in positions:
            by_lemma[v].append(k)
    added = {}
    for lemma, pos in positions.items():
        if not pos:
            continue
        for k in by_lemma[lemma] + [lemma]:
            if plain(k)[:max(pos) + 1] != plain(lemma)[:max(pos) + 1]:
                continue  # another stem (or a crasis): leave it
            nfd = ud.normalize("NFD", k)
            if "\u0308" in nfd or not any(a in nfd for a in "\u0301\u0342\u0300") or plain(k).endswith("εω"):
                continue  # unaccented, diaeresis or Ionic-genitive keys: no variants
            v = variant(k, pos)
            if v and v not in t:
                added[v] = lemma
    for lemma in positions:  # the ι headword is a form of itself
        if lemma not in t:
            added[lemma] = lemma
    t.update(added)
    p.write_text(dumps(dict(sorted(t.items()))) + "\n", encoding="utf-8")
    print(f"{len(positions)} headwords, {len(added)} ει forms and headwords added")
    for v in sorted(added)[:400]:
        print(v, added[v], sep="\t", file=open(HERE / "nt_itacism_forms.tsv", "a", encoding="utf-8"))


if __name__ == "__main__":
    (HERE / "nt_itacism_forms.tsv").write_text("form\tlemma\n", encoding="utf-8")
    main()

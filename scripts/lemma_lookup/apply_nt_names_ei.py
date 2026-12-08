"""Semitic NT names take the ει headword wherever the ει spelling is attested in the corpus (ruling,
8 Dec 2026: "in the headword ει consistently for all, if they are attested as surface form in the
corpus"; greCy is a classical-Greek tool, so the PROIEL text's spelling wins over Nestle-Aland's ι).
The gold had ι for 13 of these names (Δαυίδ, Πιλᾶτος, Ἠλίας ...; also Ἐλιακίμ in Matthew) and ει for
14 rare ones (Βενιαμείν, Luke's genealogy ...). The ι spellings are surface forms of the ει
headword in the lookup table, never headwords: no spelling-lenient matching is used anywhere.

    python scripts/lemma_lookup/apply_nt_names_ei.py

Applies nt_names_ei_dec8.tsv (ι lemma -> ει lemma in gold, lookup values, exceptions) with
apply_validator_remaps.py; for every pair in nt_names_ei_pairs.tsv puts the ει spelling in the
known-name index (grc_lemma_index.json) in place of the ι one and adds to the lookup an ι variant
of every form of the ει headword (Πειλάτῳ -> Πιλάτῳ). The forms added are listed in
nt_names_iota_forms.tsv. Rule file: greCy-tools ind.nt_names_ei.* maps. Idempotent.
"""
import csv
import json
import sys
import unicodedata as ud
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_validator_remaps as A  # noqa: E402
from format_tables import dumps  # noqa: E402

def units(s):
    out = []
    for c in ud.normalize("NFD", s):
        if ud.combining(c) and out:
            out[-1][1] += c
        else:
            out.append([c, ""])
    return out


def plain(s):
    return "".join(b.lower() for b, _ in units(s))


def epsilons(ei, i):
    """Indexes in the ει spelling of the ε dropped by the ι spelling (Βενιαμείν/Βενιαμίν: 6)."""
    f, l = plain(ei), plain(i)
    out, a, b = [], 0, 0
    while a < len(f) and b < len(l):
        if f[a:a + 2] == "ει" and l[b] == "ι" and f[a:] != l[b:]:
            out.append(a); a += 2; b += 1
        elif f[a] == l[b]:
            a += 1; b += 1
        else:
            return None
    return out if b == len(l) and out else None  # Λευείς/Λευί: the ς is an ending


def iota_form(form, drop):
    """form (spelled like the ει headword up to the last dropped ε) with those ε removed."""
    us = units(form)
    out = []
    for k, (b, m) in enumerate(us):
        if k in drop:
            continue
        if k - 1 in drop and b.lower() == "ι":
            prev = us[k - 2][0].lower() if k >= 2 else ""
            if prev in "αεο" and "\u0308" not in m:
                m = "\u0308" + m  # Σεμεείν -> Σεμεΐν (not after υ: Λευί)
        out.append(b + m)
    return ud.normalize("NFC", "".join(out))


if __name__ == "__main__":
    tsv = HERE / "nt_names_ei_dec8.tsv"
    A.main(tsv)
    pairs = {r["ei"]: r["iota"] for r in csv.DictReader(open(HERE / "nt_names_ei_pairs.tsv", encoding="utf-8"),
                                                         delimiter="\t")}
    p = A.TABLES / "grc_lemma_index.json"
    idx = json.loads(p.read_text(encoding="utf-8"))
    names = list(dict.fromkeys(n for n in idx["propn"] if n not in pairs.values()))
    names += [ei for ei in pairs if ei not in names]
    idx["propn"] = names
    p.write_text(dumps(idx) + "\n", encoding="utf-8")
    p = A.TABLES / "grc_lemma_lookup.json"
    t = json.loads(p.read_text(encoding="utf-8"))
    added = {}
    for ei, i in pairs.items():
        drop = epsilons(ei, i)
        keys = [k for k, v in t.items() if v == ei] + [ei]
        for k in keys:
            if plain(k)[:max(drop) + 2] != plain(ei)[:max(drop) + 2]:
                continue  # another stem: leave it
            v = iota_form(k, set(drop))
            if v not in t and v not in added:
                added[v] = ei
        if ei not in t:
            added[ei] = ei
    t.update(added)
    p.write_text(dumps(dict(sorted(t.items()))) + "\n", encoding="utf-8")
    with open(HERE / "nt_names_iota_forms.tsv", "w" if added else "a", encoding="utf-8") as f:
        f.write("form\tlemma\n" if added else "")
        for v in sorted(added):
            f.write(f"{v}\t{added[v]}\n")
    print(f"index: {len(pairs)} ει names; lookup: {len(added)} ι surface forms added")

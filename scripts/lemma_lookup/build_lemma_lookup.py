"""Build the lemma_lookup table (data/lookup_normalization/grc_lemma_lookup.json).

Sources, in order of precedence (later ones win):
  1. the "form" part of the GLAUx table built by build_pos_lookup.py (hand annotation
     preferred, canonical.py spelling), plus key variants: final-syllable acute written as grave
     (Λοκρόν -> Λοκρὸν), elision written with U+2019, capitalised first letter;
  2. forms of the earlier greCy table (training splits, LSJ, Bailly, GLAUx) missing from 1,
     with the lemma respelled by greCy-tools' canonical.py (added only where 1 has no key;
     lemmata unknown to LSJ, Bailly, LGPN and Logeion are left out);
  3. the converted UD-PROIEL training data: the most frequent gold lemma of a form wins.

For an evaluation table (no leak into a test set), pass the leak-free GLAUx table
(build_pos_lookup.py --exclude-ud) and --exclude-ud with the dev/test CoNLL-U files: forms of the
earlier table (2) that occur in those files and in none of --train are then left out, because
that table was itself built with GLAUx, which contains the UD test texts.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import sys
import unicodedata as ud
from pathlib import Path

APOS, RQUOTE = "ʼ", "’"
GRAVE, ACUTE = "̀", "́"
VOWELS = set("αεηιουωΑΕΗΙΟΥΩ")


def conllu_tokens(path):
    for line in open(path, encoding="utf8"):
        c = line.rstrip("\n").split("\t")
        if len(c) == 10 and c[0].isdigit():
            yield ud.normalize("NFC", c[1]), ud.normalize("NFC", c[2])


def grave_variant(w: str) -> str | None:
    """Λοκρόν -> Λοκρὸν: an acute with no vowel after it becomes grave."""
    d = ud.normalize("NFD", w)
    i = d.rfind(ACUTE)
    if i < 0 or any(c in VOWELS for c in d[i + 1:]):
        return None
    return ud.normalize("NFC", d[:i] + GRAVE + d[i + 1:])


def variants(k: str):
    g = grave_variant(k)
    forms = [x for x in (k, g) if x]
    forms += [x.replace(APOS, RQUOTE) for x in forms if APOS in x]
    for v in forms[1:]:
        yield v
    for v in forms:
        if v[:1].islower():
            yield v[:1].upper() + v[1:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--glaux", required=True, help="table from build_pos_lookup.py (JSON with a 'form' part)")
    ap.add_argument("--old", required=True, help="earlier greCy lemma lookup JSON")
    ap.add_argument("--train", nargs="+", required=True, help="converted UD-PROIEL train CoNLL-U")
    ap.add_argument("--canonical", required=True, help="dir holding greCy-tools canonical.py")
    ap.add_argument("--lexica", required=True, help="greCy-tools data/lexica")
    ap.add_argument("--exclude-ud", nargs="*", default=[], help="dev/test CoNLL-U (evaluation table)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sys.path.insert(0, a.canonical)
    from canonical import Canonicalizer  # noqa
    canon = Canonicalizer.from_dir(Path(a.lexica))

    base = json.load(open(a.glaux, encoding="utf8"))["form"]
    table = dict(base)
    for k, v in base.items():
        for x in variants(k):
            table.setdefault(x, v)
    n1 = len(table)

    train_forms = collections.defaultdict(collections.Counter)
    for p in a.train:
        for w, l in conllu_tokens(p):
            train_forms[w][l] += 1
    held = set()
    for p in a.exclude_ud:
        held.update(w for w, _ in conllu_tokens(p))
    held -= set(train_forms)

    old = json.load(open(a.old, encoding="utf8"))
    added = dropped = 0
    for k, v in old.items():
        if k in table:
            continue
        if k in held:
            dropped += 1
            continue
        r = canon.resolve(v)
        if r.action == "drop":  # lemma unknown to LSJ, Bailly, LGPN and Logeion
            continue
        table[k] = r.lemma or v
        added += 1

    won = 0
    for w, c in train_forms.items():
        l = c.most_common(1)[0][0]
        if table.get(w) != l:
            won += 1
        table[w] = l
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from format_tables import dumps  # noqa
    text = dumps(dict(sorted(table.items()))) + "\n"
    if a.out.endswith(".gz"):
        with gzip.open(a.out, "wt", encoding="utf8") as f:
            f.write(text)
    else:
        Path(a.out).write_text(text, encoding="utf-8")
    print(f"GLAUx + variants {n1}; earlier table added {added}, left out (test forms) {dropped}; "
          f"train lemma wins {won}; total {len(table)}")


if __name__ == "__main__":
    main()

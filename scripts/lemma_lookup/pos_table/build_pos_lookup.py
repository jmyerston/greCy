"""Build a POS-aware lemma lookup table from GLAUx, preferring hand-annotated (manual) sentences.

Output JSON:
  {"pos": {form: {CLASS: lemma}}, "form": {form: lemma}, "classes": {...}, "meta": {...}}

Keys are normalized forms (see normalize_form). CLASS is a coarse part-of-speech class shared
by GLAUx's AGDT tags and UD UPOS (see AGDT2CLASS / UPOS2CLASS), coarse on purpose so that
the usual tagger confusions (DET/PRON, ADV/PART/CONJ, NOUN/PROPN, VERB/AUX) do not change the key.

Choice of lemma for a key: if any manual sentence attests the key, the most frequent manual lemma
(ties: auto count, then overall frequency); otherwise the most frequent automatic lemma.
Automatic lemmata must pass greCy-tools' Canonicalizer (LSJ > Bailly > LGPN, Logeion keep-only);
manual lemmata are kept even when unattested there, but take the canonical spelling when it exists.

--exclude-ud FILES: drop every GLAUx sentence sharing a word 5-gram with these CoNLL-U files
(accents, case, punctuation ignored), or identical to one of their sentences shorter than 5 words.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import re
import sys
import unicodedata as ud
from pathlib import Path

APOS = "ʼ"
APOS_VARIANTS = "\u2019\u1fbd\u1fbf'\u2018"  # elision marks seen in sources

AGDT2CLASS = {
    "n": "NOUN", "v": "VERB", "t": "VERB", "a": "ADJ", "m": "NUM",
    "p": "PRON", "l": "PRON",
    "r": "ADP",
    "d": "ADV", "g": "ADV", "c": "ADV", "b": "ADV", "i": "ADV", "e": "ADV",
}
UPOS2CLASS = {
    "NOUN": "NOUN", "PROPN": "NOUN", "VERB": "VERB", "AUX": "VERB", "ADJ": "ADJ", "NUM": "NUM",
    "PRON": "PRON", "DET": "PRON", "ADP": "ADP",
    "ADV": "ADV", "PART": "ADV", "CCONJ": "ADV", "SCONJ": "ADV", "INTJ": "ADV",
}

GRAVE, ACUTE = "̀", "́"
ACCENTS = {"́", "̀", "͂"}


def normalize_form(w: str) -> str:
    """NFC; elision -> U+02BC; grave -> acute; a second (enclitic) acute dropped."""
    w = ud.normalize("NFC", w.strip())
    if w and w[-1] in APOS_VARIANTS:
        w = w[:-1] + APOS
    w = w.replace("’", APOS)
    d = ud.normalize("NFD", w).replace(GRAVE, ACUTE)
    # enclitic accent: ἄνθρωπός -> ἄνθρωπος (keep only the first accent)
    out, seen = [], False
    for c in d:
        if c in ACCENTS:
            if seen:
                continue
            seen = True
        out.append(c)
    return ud.normalize("NFC", "".join(out))


def normalize_lemma(l: str) -> str:
    l = ud.normalize("NFC", l.strip()).replace("’", APOS)
    return re.sub(r"\d+$", "", l)


def fold(s: str) -> str:
    s = "".join(c for c in ud.normalize("NFD", s) if not ud.combining(c)).lower().replace("ς", "σ")
    return re.sub(r"[^\w]", "", s)


def ud_sentences(path: Path):
    cur = []
    for line in path.open(encoding="utf-8"):
        line = line.rstrip("\n")
        if not line:
            if cur:
                yield cur
            cur = []
        elif not line.startswith("#"):
            c = line.split("\t")
            if c[0].isdigit():
                cur.append(c[1])
    if cur:
        yield cur


def ngrams(words, n=5):
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def load_exclusion(paths):
    grams, short = set(), set()
    for p in paths:
        for s in ud_sentences(Path(p)):
            w = [x for x in (fold(t) for t in s) if x]
            if len(w) >= 5:
                grams |= ngrams(w)
            elif w:
                short.add(tuple(w))
    return grams, short


def glaux_sentences(paths):
    for p in paths:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                doc, sid, analysis, toks = line.rstrip("\n").split("\t", 3)
                words = [t.split("\x1e") for t in toks.split("\x1f")] if toks else []
                yield doc, sid, analysis, words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glaux", nargs="+", required=True)
    ap.add_argument("--lexica", required=True, help="greCy-tools data/lexica")
    ap.add_argument("--canonical", required=True, help="dir holding greCy-tools canonical.py")
    ap.add_argument("--exclude-ud", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-manual-preference", action="store_true",
                    help="ablation: pool manual and auto counts")
    a = ap.parse_args()

    sys.path.insert(0, a.canonical)
    from canonical import Canonicalizer  # noqa
    canon = Canonicalizer.from_dir(Path(a.lexica))

    grams, short = load_exclusion(a.exclude_ud) if a.exclude_ud else (set(), set())

    # counts[(form, cls)][lemma] = [manual, auto]
    counts = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    st = collections.Counter()
    lemma_cache = {}
    for doc, sid, analysis, words in glaux_sentences(a.glaux):
        st["sentences"] += 1
        if grams or short:
            fw = [x for x in (fold(w[0]) for w in words if not w[3]) if x]
            if (len(fw) >= 5 and not grams.isdisjoint(ngrams(fw))) or (len(fw) < 5 and tuple(fw) in short):
                st["sentences_excluded"] += 1
                st["tokens_excluded"] += len(words)
                continue
        manual = analysis == "manual"
        for form, lemma, postag, artificial in words:
            if artificial or not form or not postag:
                continue
            p = postag[0]
            if p in ("u", "z", "x", "-"):
                continue
            if form.startswith("-") or form.endswith("-") or not lemma:
                st["split_fragments"] += 1
                continue
            f = normalize_form(form)
            if not any(c.isalpha() for c in f):
                continue
            raw = normalize_lemma(lemma)
            if raw not in lemma_cache:
                r = canon.resolve(raw)
                lemma_cache[raw] = (r.lemma if r.action != "drop" else None)
            canon_l = lemma_cache[raw]
            if canon_l is None:
                if not manual:
                    st["auto_tokens_dropped_by_filter"] += 1
                    continue
                st["manual_tokens_unattested_kept"] += 1
                canon_l = raw
            cls = AGDT2CLASS.get(p)
            if cls is None:
                st["unknown_pos"] += 1
                continue
            counts[(f, cls)][canon_l][0 if manual else 1] += 1
            st["manual_tokens" if manual else "auto_tokens"] += 1

    def choose(lemmas):
        if a.no_manual_preference:
            return max(lemmas.items(), key=lambda kv: (kv[1][0] + kv[1][1], kv[0]))[0], "pooled"
        if any(v[0] for v in lemmas.values()):
            return max(lemmas.items(), key=lambda kv: (kv[1][0], kv[1][1], kv[0]))[0], "manual"
        return max(lemmas.items(), key=lambda kv: (kv[1][1], kv[0]))[0], "auto"

    pos_table = collections.defaultdict(dict)
    by_form = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    src = collections.Counter()
    overrides = 0
    for (f, cls), lemmas in counts.items():
        lem, s = choose(lemmas)
        pos_table[f][cls] = lem
        src[s] += 1
        if s == "manual":
            auto_best = max(lemmas.items(), key=lambda kv: kv[1][1])
            if auto_best[1][1] > 0 and auto_best[0] != lem:
                overrides += 1
        for l, (m, au) in lemmas.items():
            by_form[f][l][0] += m
            by_form[f][l][1] += au
    form_table = {f: choose(ls)[0] for f, ls in by_form.items()}
    # drop POS entries that agree with the form-only lemma when the form has just one class:
    # keep everything, it is simpler for the runtime; size is reported instead.
    multi = sum(1 for f, d in pos_table.items() if len(set(d.values())) > 1)
    meta = dict(stats=dict(st), keys=len(counts), forms=len(form_table), key_source=dict(src),
                manual_overrides_auto_majority=overrides, forms_with_pos_dependent_lemma=multi,
                excluded_ud=[Path(p).name for p in a.exclude_ud], manual_preference=not a.no_manual_preference)
    out = {"meta": meta, "classes": UPOS2CLASS, "pos": pos_table, "form": form_table}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

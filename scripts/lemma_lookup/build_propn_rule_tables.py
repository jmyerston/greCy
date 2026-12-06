"""Build the proper-noun tables for grecy_propn_rule_lemmatizer (spaCy rule lemmatizer layout).

    python scripts/lemma_lookup/build_propn_rule_tables.py \
        --train TRAIN.conllu [...] --lexica GRECY_TOOLS/data/lexica --canonical GRECY_TOOLS/lemma_lookup \
        [--lookup LOOKUP.json] --out data/lookup_normalization/grc_propn_rule_tables.json

Same method as greCy-tools' build_propn_tables.py, written straight to spaCy tables:
  lemma_rules / lemma_rules_groups  suffix rewrites learned from the PROPN tokens of the given
        training treebanks, on diacritic-free strings, grouped by Case/Number/Gender, plus a
        group for any morphology; lemma suffixes most frequent first
  lemma_index   known names: LSJ, Bailly, LGPN, training-treebank lemmata, Logeion, and the
        capitalised lemmata of the lookup table (optional), spelled by the highest authority
  lemma_propn_gender   genders from LGPN
  lemma_exc     empty (to be filled by hand)
Only names written as names are kept: capital first letter, no other capitals, letters only.
For an evaluation, the lookup table and treebanks must not contain the test texts.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
import unicodedata as ud
from pathlib import Path

MAX_CONTEXT = 2
TOP_N = 3
FEATS = ("Case", "Number", "Gender")


def well_formed(w: str) -> bool:
    return bool(w) and w[0].isupper() and w.isalpha() and not any(c.isupper() for c in w[1:])


def propn_tokens(paths):
    for path in paths:
        for line in open(path, encoding="utf-8"):
            x = line.rstrip("\n").split("\t")
            if len(x) == 10 and x[0].isdigit() and x[3] == "PROPN":
                feats = dict(kv.split("=", 1) for kv in x[5].split("|") if "=" in kv)
                yield ud.normalize("NFC", x[1]), ud.normalize("NFC", x[2]), feats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="+", required=True)
    ap.add_argument("--lexica", required=True)
    ap.add_argument("--canonical", required=True, help="folder holding greCy-tools canonical.py")
    ap.add_argument("--lookup", help="lemma table: {form: lemma} or POS table with a 'form' part")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sys.path.insert(0, a.canonical)
    from canonical import Canonicalizer, fold, nfc  # noqa

    rules = collections.defaultdict(collections.Counter)
    tb = collections.Counter()
    n = 0
    for form, lemma, feats in propn_tokens(a.train):
        n += 1
        if well_formed(lemma):
            tb[lemma] += 1
        x, y = fold(form), fold(lemma)
        if not x or not y or x[0] != y[0]:
            continue
        i = 0
        while i < min(len(x), len(y)) and x[i] == y[i]:
            i += 1
        key = tuple(feats.get(k, "") for k in FEATS)
        for extra in range(MAX_CONTEXT + 1):
            j = max(0, i - extra)
            for k in (key, ("", "", "")):
                rules[(k, x[j:])][y[j:]] += 1

    canon = Canonicalizer.from_dir(Path(a.lexica))
    lgpn = json.loads((Path(a.lexica) / "lgpn_names.json").read_text(encoding="utf-8"))
    priority = {"LSJ": 6, "Bailly": 5, "LGPN": 4, "treebank": 3, "Logeion": 2, "table": 1}
    names: dict = {}

    def add(w, source):
        w = nfc(w)
        if not well_formed(w):
            return
        e = names.setdefault(fold(w), {"name": w, "rank": 0, "gender": set(), "variants": set()})
        e["variants"].add(w)
        if priority[source] > e["rank"]:
            e["name"], e["rank"] = w, priority[source]
        if source == "LGPN":
            e["gender"].update(lgpn[w].get("gender", {}))

    for layer, words in canon.layers:
        for w in words:
            add(w, layer)
    for w in tb:
        add(w, "treebank")
    for w in canon.logeion:
        add(w, "Logeion")
    if a.lookup:
        t = json.loads(Path(a.lookup).read_text(encoding="utf-8"))
        for w in set((t["form"] if "form" in t and isinstance(t["form"], dict) else t).values()):
            add(w, "table")

    index, gender = [], {}
    for _, e in sorted(names.items()):
        for w in [e["name"]] + sorted(e["variants"] - {e["name"]}):
            index.append(w)
            if e["gender"]:
                gender[w] = "".join(sorted(e["gender"]))
    by_key = collections.defaultdict(list)
    for (k, suffix), c in sorted(rules.items()):
        for new, _ in c.most_common(TOP_N):
            by_key[k].append([suffix, new])
    lemma_rules, groups = {}, []
    for k in sorted(by_key, key=lambda v: (-sum(map(bool, v)), v)):
        name = "propn_" + ("_".join(v.lower() for v in k if v) or "any")
        lemma_rules[name] = by_key[k]
        groups.append([name, [f"{f}={v}" for f, v in zip(FEATS, k) if v]])
    out = {"lemma_index": {"propn": index}, "lemma_exc": {"propn": {}}, "lemma_rules": lemma_rules,
           "lemma_rules_groups": {"propn": groups}, "lemma_propn_gender": gender}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{n:,} train PROPN tokens, {sum(map(len, by_key.values())):,} rules in {len(groups)} groups, "
          f"{len(names):,} names ({len(index):,} spellings)")


if __name__ == "__main__":
    main()

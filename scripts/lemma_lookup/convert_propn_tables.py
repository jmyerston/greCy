"""Convert greCy's proper-noun tables to spaCy rule-lemmatizer tables.

Input : data/lookup_normalization/grc_propn_lemmatizer.json
        {"rules": {"Case|Number|Gender|suffix": [new_suffix, ...]},
         "names": {folded: [name, gender, [other spellings]]}}
Output: data/lookup_normalization/grc_propn_rule_tables.json with the tables
        lemma_index, lemma_exc, lemma_rules, lemma_rules_groups, lemma_propn_gender
        (layout of spaCy's Spanish rule lemmatizer, keyed by "propn").
Suffixes stay without diacritics, as before; the lemmatizer folds forms before applying them.
"""
import sys
from collections import defaultdict

import srsly

FEATS = ("Case", "Number", "Gender")


def convert(old: dict) -> dict:
    index, gender = [], {}
    for _, (name, g, variants) in sorted(old["names"].items()):
        index.append(name)
        if g:
            gender[name] = g
        for v in variants:
            if v != name:
                index.append(v)
                if g:
                    gender[v] = g
    by_key = defaultdict(list)
    for key, news in old["rules"].items():
        *vals, suffix = key.split("|")
        for new in news:
            by_key[tuple(vals)].append([suffix, new])
    rules, groups = {}, []
    # most specific group first; the group without features (any morphology) last
    for vals in sorted(by_key, key=lambda v: (-sum(map(bool, v)), v)):
        feats = [f"{f}={v}" for f, v in zip(FEATS, vals) if v]
        name = "propn_" + ("_".join(v.lower() for v in vals if v) or "any")
        rules[name] = sorted(by_key[vals], key=lambda r: -len(r[0]))
        groups.append([name, feats])
    return {
        "lemma_index": {"propn": index},
        "lemma_exc": {"propn": {}},
        "lemma_rules": rules,
        "lemma_rules_groups": {"propn": groups},
        "lemma_propn_gender": gender,
    }


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "data/lookup_normalization/grc_propn_lemmatizer.json"
    dst = sys.argv[2] if len(sys.argv) > 2 else "data/lookup_normalization/grc_propn_rule_tables.json"
    srsly.write_json(dst, convert(srsly.read_json(src)), indent=0)

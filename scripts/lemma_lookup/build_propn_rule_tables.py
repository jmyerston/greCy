"""Build the proper-noun tables of the Ancient Greek lemmatizer (spaCy rule lemmatizer tables).

    python scripts/lemma_lookup/build_propn_rule_tables.py \
        --train TRAIN.conllu [...] --lexica GRECY_TOOLS/data/lexica --canonical GRECY_TOOLS/lemma_lookup \
        [--lookup LOOKUP.json] [--redirect data/lookup_normalization/grc_propn_attic.tsv] \
        --out-dir data/lookup_normalization

Same method as greCy-tools' build_propn_tables.py, written straight to spaCy tables, one file per
table as in spacy-lookups-data (grc_lemma_rules.json, grc_lemma_rules_groups.json,
grc_lemma_index.json, grc_lemma_exc.json):
  lemma_rules / lemma_rules_groups  suffix rewrites learned from the PROPN tokens of the given
        training treebanks, on diacritic-free strings, grouped by Case/Number/Gender, plus a
        group for any morphology; lemma suffixes most frequent first
  lemma_index   known names: LSJ, Bailly, LGPN, training-treebank lemmata, Logeion, and the
        capitalised lemmata of the lookup table (optional), spelled by the highest authority
  lemma_exc     training forms the rules and names get wrong, with a consistent gold lemma
        (at least --exc-min tokens, --exc-share of them with that lemma), plus HAND_EXC and
        INDECLINABLE (self-mapping), plus
        the convention spelling of names (--redirect: Ionic Πυθαγόρης -> Attic Πυθαγόρας)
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

# irregular names the rules cannot reach (suppletive or contracted stems)
HAND_EXC = {
    "Ζεύς": "Ζεύς Ζεῦ Διός Διί Δία Ζηνός Ζηνί Ζῆνα Διὶ Δίʼ",
    "Ἄρης": "Ἄρεος Ἄρεως Ἄρει Ἄρη Ἄρην Ἄρεϊ Ἄρηος Ἄρηι Ἄρεα",
    "Ἑρμῆς": "Ἑρμοῦ Ἑρμῇ Ἑρμῆν Ἑρμῆ Ἑρμέω Ἑρμέῃ Ἑρμέην Ἑρμείας Ἑρμείαο Ἑρμείᾳ Ἑρμείαν",
    "Ποσειδῶν": "Ποσειδῶνος Ποσειδῶνι Ποσειδῶνα Ποσειδῶ Ποσειδάων Ποσειδάωνος Ποσειδάωνι Ποσειδάωνα "
                "Ποσειδέων Ποσειδέωνος Ποσειδέωνι Ποσειδέωνα Ποσειδάον",
}
# indeclinable foreign names that end like Greek words (vowel, ν, ρ), so the final-letter test of
# the lemmatizer (foreign_endings) does not protect them: they map to themselves
INDECLINABLE = "Τῦβι Παῦνι Φαῶφι Παχών Ἁθύρ Μεχείρ Μεσορή"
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


def learn_exceptions(tables: dict, a, canon) -> dict:
    """Run the component on the training PROPN tokens (gold morphology, no upstream lemma) and keep
    the forms it gets wrong whose gold lemma is consistent."""
    import spacy
    from spacy.lookups import Lookups
    from spacy.tokens import Doc
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from custom_functions import NameRules  # noqa
    nlp = spacy.blank("grc")
    lk = Lookups()
    for t, d in tables.items():
        lk.add_table(t, d)
    names = NameRules(lk)
    seen = collections.defaultdict(collections.Counter)
    for form, lemma, feats in propn_tokens(a.train):
        if well_formed(form):
            seen[(form, "|".join(f"{k}={v}" for k, v in sorted(feats.items())))][canon.spelling(lemma)] += 1
    by_form = collections.defaultdict(collections.Counter)
    wrong = collections.Counter()
    for (form, morph), lemmas in seen.items():
        doc = Doc(nlp.vocab, words=[form], pos=["PROPN"], morphs=[morph])
        got = names.lemmatize(doc[0], "")
        for lem, n in lemmas.items():
            by_form[form][lem] += n
            if got != lem:
                wrong[form] += n
    out = {}
    for form, lemmas in by_form.items():
        lem, n = lemmas.most_common(1)[0]
        total = sum(lemmas.values())
        if wrong[form] and n >= a.exc_min and n / total >= a.exc_share and well_formed(lem):
            out[form] = lem
    return out


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from format_tables import dumps  # noqa
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="+", required=True)
    ap.add_argument("--lexica", required=True)
    ap.add_argument("--canonical", required=True, help="folder holding greCy-tools canonical.py")
    ap.add_argument("--lookup", help="lemma table: {form: lemma} or POS table with a 'form' part")
    ap.add_argument("--out-dir", required=True, help="writes grc_lemma_{rules,rules_groups,index,exc}.json")
    ap.add_argument("--redirect", help="TSV with columns name, attic: the convention's spelling of a name")
    ap.add_argument("--exc-min", type=int, default=2)
    ap.add_argument("--exc-share", type=float, default=0.9)
    ap.add_argument("--no-learned-exc", action="store_true")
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

    index = []
    for _, e in sorted(names.items()):
        for w in [e["name"]] + sorted(e["variants"] - {e["name"]}):
            index.append(w)
    by_key = collections.defaultdict(list)
    for (k, suffix), c in sorted(rules.items()):
        for new, _ in c.most_common(TOP_N):
            by_key[k].append([suffix, new])
    lemma_rules, groups = {}, []
    for k in sorted(by_key, key=lambda v: (-sum(map(bool, v)), v)):
        name = "propn_" + ("_".join(v.lower() for v in k if v) or "any")
        lemma_rules[name] = by_key[k]
        groups.append([name, [f"{f}={v}" for f, v in zip(FEATS, k) if v]])
    exc = {f: [lem] for lem, fs in HAND_EXC.items() for f in fs.split()}
    for name in INDECLINABLE.split():
        exc.setdefault(name, [name])
    redirect = {}
    if a.redirect:
        for line in open(a.redirect, encoding="utf-8").read().splitlines()[1:]:
            if line.strip():
                src, dst = line.split("\t")[:2]
                redirect[nfc(src)] = nfc(dst)
        for dst in redirect.values():
            if dst not in index:
                index.append(dst)
        for src, dst in redirect.items():
            exc[src] = [dst]
    out = {"lemma_index": {"propn": index}, "lemma_exc": {"propn": exc}, "lemma_rules": lemma_rules,
           "lemma_rules_groups": {"propn": groups}}
    if not a.no_learned_exc:
        learned = learn_exceptions(out, a, canon)
        for f, lem in learned.items():
            exc.setdefault(f, [lem])
        print(f"{len(learned):,} learned exceptions, {len(exc):,} in all")
    exc_path = Path(a.out_dir) / "grc_lemma_exc.json"
    if exc_path.exists():  # keep the other parts of speech of lemma_exc (e.g. "noun", "adj")
        for pos, entries in json.loads(exc_path.read_text(encoding="utf-8")).items():
            if pos != "propn":
                out["lemma_exc"][pos] = entries
    for table, data in out.items():
        path = Path(a.out_dir) / f"grc_{table}.json"
        path.write_text(dumps(data) + "\n", encoding="utf-8")
    print(f"{n:,} train PROPN tokens, {sum(map(len, by_key.values())):,} rules in {len(groups)} groups, "
          f"{len(names):,} names ({len(index):,} spellings)")


if __name__ == "__main__":
    main()

"""Score greCy's lemmatizer on held-out units (the held-out-author test).

    python scripts/heldout/eval_heldout.py --units nt herodotus [--no-reference]

Needs build_heldout.py and tag_heldout.py first. For each unit, the lemmatizer of
scripts/custom_functions.py runs on the tagged gold sentences (predicted UPOS and morphology) with:
  heldout         the held-out tables, Morpheus tables learned from the held-out train.conllu
                  (this is the test's result)
  heldout_lookup  the held-out lookup table alone (spaCy's lookup mode, no Morpheus, no name rules)
  shipped         reference only, leaky: the shipped tables, Morpheus tables learned from the
                  whole UD training split (as in the released pipeline); not computed for units
                  with "rebuild": false (PapyGreek), where it equals heldout
Score: spaCy's lemma_acc, an exact string match of the lemma on every token with a gold lemma
(punctuation included), as `spacy evaluate` reports it; spacy_lemma_acc is the same number from
spaCy's Scorer, as a check. "unseen" = forms absent from the held-out
training split; "tagger_unseen" = sentences the tagger did not train on (UD-PROIEL dev and test;
all of a "treebank" unit such as PTNK). For PTNK, "heldout_raw_gold" scores against PTNK's own
lemmata, before normalize_gold.
Writes metrics/heldout/UNIT.json and metrics/heldout/summary.md (all units scored so far).
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
import time
from pathlib import Path

import spacy
from spacy.lookups import Lookups
from spacy.tokens import Doc, DocBin
from spacy.training import Example

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import find_table, load_units, nfc, read_conllu, read_table  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import custom_functions  # noqa: E402,F401  registers the grc "grecy_lemmatizer" factory

TABLES = ["lemma_lookup", "lemma_index", "lemma_exc", "lemma_rules", "lemma_rules_groups"]
VARIANTS = ("heldout", "heldout_lookup", "shipped")


SHIPPED_TABLES = ROOT / "data" / "lookup_normalization"


def load_lookups(d: Path) -> Lookups:
    lk = Lookups()
    for t in TABLES:
        lk.add_table(t, read_table(find_table(d, t)))
    # lemma_redirect holds the rule file's lemma -> lemma decisions, no forms of any text: the
    # shipped one is used unless the unit's tables carry their own
    try:
        lk.add_table("lemma_redirect", read_table(find_table(d, "lemma_redirect")))
    except FileNotFoundError:
        p = SHIPPED_TABLES / "grc_lemma_redirect.json"
        if p.exists():
            lk.add_table("lemma_redirect", read_table(p))
    return lk


def train_examples(vocab, path: Path):
    out = []
    for s in read_conllu(path):
        rows = s.words
        words = [nfc(r[1]) for r in rows]
        ref = Doc(vocab, words=words, pos=[r[3] for r in rows],
                  morphs=[r[5] if r[5] != "_" else "" for r in rows], lemmas=[nfc(r[2]) for r in rows])
        out.append(Example(Doc(vocab, words=words), ref))
    return out


def make_lemmatizer(nlp_lang, lookups: Lookups, train: Path | None, mode: str = "rule"):
    nlp = spacy.blank(nlp_lang)
    lem = nlp.add_pipe("grecy_lemmatizer", config={"mode": mode, "morpheus": mode == "rule"})
    examples = train_examples(nlp.vocab, train) if (train and mode == "rule") else None
    lem.initialize(get_examples=(lambda: examples) if examples else None, nlp=nlp, lookups=lookups)
    return nlp, lem


def score(docs, preds, train_forms, tagger_seen=True, gold_key="gold_lemma"):
    c = collections.Counter()
    by_pos = collections.defaultdict(lambda: [0, 0])
    errors = collections.Counter()
    for doc, pred in zip(docs, preds):
        tagger_unseen = not tagger_seen or doc.user_data.get("split") in ("dev", "test")
        for i, tok in enumerate(doc):
            upos = doc.user_data["gold_upos"][i]
            gold = doc.user_data[gold_key][i]
            if not gold:
                continue  # no gold lemma: not scored (as spaCy's Scorer)
            ok = pred[i] == gold
            unseen = tok.text not in train_forms
            for k, on in (("all", True), ("unseen", unseen), ("tagger_unseen", tagger_unseen)):
                if on:
                    c[k] += 1
                    c[k + "_ok"] += ok
            by_pos[upos][0] += 1
            by_pos[upos][1] += ok
            if not ok:
                errors[(tok.text, gold, pred[i])] += 1
    pct = lambda k: round(100 * c[k + "_ok"] / c[k], 2) if c[k] else None  # noqa: E731
    return {
        "tokens": c["all"], "acc": pct("all"),
        "unseen_tokens": c["unseen"], "unseen_acc": pct("unseen"),
        "tagger_unseen_tokens": c["tagger_unseen"], "tagger_unseen_acc": pct("tagger_unseen"),
        "by_gold_upos": {p: {"tokens": n, "acc": round(100 * ok / n, 2)} for p, (n, ok) in sorted(by_pos.items())},
        "top_errors": [{"form": f, "gold": g, "pred": p, "n": n} for (f, g, p), n in errors.most_common(50)],
    }


def spacy_lemma_acc(docs, preds, gold_key="gold_lemma"):
    """spaCy's own lemma_acc (Scorer.score_token_attr), on the same tokens."""
    from spacy.scorer import Scorer
    examples = []
    for d, p in zip(docs, preds):
        pred = Doc(d.vocab, words=[t.text for t in d], lemmas=p)
        gold = Doc(d.vocab, words=[t.text for t in d], lemmas=d.user_data[gold_key])
        examples.append(Example(pred, gold))
    return round(100 * Scorer.score_token_attr(examples, "lemma")["lemma_acc"], 2)


def lemmatize(nlp, lem, docs):
    preds = []
    for d in docs:
        doc = d.copy()
        for t in doc:
            t.lemma_ = ""
        lem(doc)
        preds.append([t.lemma_ for t in doc])
    return preds


def summary(metrics_dir: Path):
    rows = []
    for p in sorted(metrics_dir.glob("*.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        if "variants" in m:
            rows.append(m)
    if not rows:
        return
    lines = ["# Held-out lemma test", "",
             "Lemma accuracy (%, spaCy's lemma_acc: exact match on every token), gold tokenization, predicted tags. "
             "Unseen = forms absent from the held-out training split. "
             "Tagger-unseen = sentences the tagger did not train on (UD-PROIEL dev+test; all of PapyGreek and PTNK). "
             "Raw gold = the other treebank's own lemmata, before conversion to greCy's convention. "
             "Shipped = released tables (leaky for units inside them), for reference; "
             "PapyGreek is scored with the shipped tables (it shares no text with them).", "",
             "| Held-out unit | tokens | unseen forms % | lookup alone | **held-out** | held-out, unseen forms | "
             "held-out, tagger-unseen sentences | held-out, raw gold | shipped (leaky) |",
             "|---|---|---|---|---|---|---|---|---|"]
    tot = collections.Counter()
    for m in rows:
        v = m["variants"]
        h, lk, sh = v["heldout"], v.get("heldout_lookup", {}), v.get("shipped", {})
        lines.append(f"| {m['label']} | {h['tokens']:,} | {100 * h['unseen_tokens'] / h['tokens']:.1f} | "
                     f"{lk.get('acc', '–')} | **{h['acc']}** | {h['unseen_acc']} | "
                     f"{h['tagger_unseen_acc'] if h['tagger_unseen_acc'] is not None else '–'} | "
                     f"{v.get('heldout_raw_gold', {}).get('acc', '–')} | {sh.get('acc', '–')} |")
        tot["tokens"] += h["tokens"]
        tot["ok"] += h["acc"] * h["tokens"] / 100
        tot["unseen"] += h["unseen_tokens"]
        tot["unseen_ok"] += h["unseen_acc"] * h["unseen_tokens"] / 100 if h["unseen_tokens"] else 0
    if len(rows) > 1:
        lines.append(f"| **All (per token)** | {tot['tokens']:,} | {100 * tot['unseen'] / tot['tokens']:.1f} | | "
                     f"**{100 * tot['ok'] / tot['tokens']:.2f}** | {100 * tot['unseen_ok'] / max(tot['unseen'], 1):.2f} | | | |")
    lines += ["", "Units overlap when both an author and one of its books are scored (e.g. nt and luke).",
              "Details, per-POS accuracy and the most frequent errors: metrics/heldout/UNIT.json.", ""]
    (metrics_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--units", nargs="+", default=["papygreek"])
    ap.add_argument("--units-file", type=Path)
    ap.add_argument("--heldout", type=Path, default=ROOT / "corpus" / "heldout")
    ap.add_argument("--tables", type=Path, default=ROOT / "data" / "lookup_normalization")
    ap.add_argument("--full-train", type=Path,
                    default=ROOT / "assets" / "UD_Ancient_Greek-PROIEL" / "grc_proiel-ud-train.conllu")
    ap.add_argument("--metrics", type=Path, default=ROOT / "metrics" / "heldout")
    ap.add_argument("--no-reference", action="store_true", help="skip the leaky 'shipped' reference")
    a = ap.parse_args()
    units = load_units(a.units_file)
    a.metrics.mkdir(parents=True, exist_ok=True)
    shipped = None
    for u in a.units:
        t0 = time.time()
        d = a.heldout / u
        nlp = spacy.blank("grc")
        docs = list(DocBin().from_disk(d / "tagged.spacy").get_docs(nlp.vocab))
        train_forms = {nfc(r[1]) for s in read_conllu(d / "train.conllu") for r in s.words}
        res = {}
        seen = not units.get(u, {}).get("treebank")
        raw = any(d.user_data.get("raw_lemma") != d.user_data["gold_lemma"] for d in docs)
        lookups = load_lookups(d / "tables")
        n, lem = make_lemmatizer("grc", lookups, d / "train.conllu")
        preds = lemmatize(n, lem, docs)
        res["heldout"] = score(docs, preds, train_forms, seen)
        res["heldout"]["spacy_lemma_acc"] = spacy_lemma_acc(docs, preds)
        if raw:  # the treebank's own lemmata, before normalize_gold
            res["heldout_raw_gold"] = score(docs, preds, train_forms, seen, "raw_lemma")
        print(f"{u} heldout {res['heldout']['acc']} ({time.time() - t0:.0f}s)", flush=True)
        n, lem = make_lemmatizer("grc", lookups, None, mode="lookup")
        res["heldout_lookup"] = score(docs, lemmatize(n, lem, docs), train_forms, seen)
        if not a.no_reference and units.get(u, {}).get("rebuild") is not False:
            if shipped is None:
                shipped = make_lemmatizer("grc", load_lookups(a.tables), a.full_train)
            res["shipped"] = score(docs, lemmatize(*shipped, docs), train_forms, seen)
        out = {"unit": u, "label": units.get(u, {}).get("label", u),
               "build": json.loads((d / "build.json").read_text(encoding="utf-8")).get("stats", {}),
               "variants": res}
        (a.metrics / f"{u}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(u, {k: v["acc"] for k, v in res.items()}, f"unseen {res['heldout']['unseen_acc']}",
              f"({time.time() - t0:.0f}s)", flush=True)
    summary(a.metrics)
    print((a.metrics / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

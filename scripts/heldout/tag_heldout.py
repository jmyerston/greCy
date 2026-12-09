"""Tag the gold sentences of each held-out unit with a trained pipeline (gold tokenization), without
its lemmatizer, and save them for eval_heldout.py.

    python scripts/heldout/tag_heldout.py MODEL --units nt herodotus [--gpu-id 0]

MODEL is a pipeline directory (e.g. training/transformer/proiel/model-best) or an installed package.
Every lemmatizer (and entity) component is left out, so the tagger, morphologizer and parser
of any greCy PROIEL pipeline can be used. Writes corpus/heldout/UNIT/tagged.spacy; the gold lemma,
UPOS, split and sent_id of each sentence go in doc.user_data.

The tagger is not held out: it was trained on the training split, which includes most units'
sentences. eval_heldout.py therefore also scores the dev+test sentences alone ("tagger unseen").
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import spacy
from spacy.tokens import Doc, DocBin

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import nfc, read_conllu  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def gold_docs(vocab, path: Path):
    split = ""
    for s in read_conllu(path):
        for c in s.comments:
            if c.startswith("# split ="):
                split = c.split("=", 1)[1].strip()
        rows = s.words
        words = [nfc(r[1]) for r in rows]
        spaces = ["SpaceAfter=No" not in r[9] for r in rows]
        doc = Doc(vocab, words=words, spaces=spaces)
        doc.user_data["gold_lemma"] = [nfc(r[2]) for r in rows]
        doc.user_data["raw_lemma"] = [nfc(re.search(r"RawLemma=([^|]*)", r[9]).group(1)) if "RawLemma=" in r[9]
                                      else nfc(r[2]) for r in rows]
        doc.user_data["gold_upos"] = [r[3] for r in rows]
        doc.user_data["split"] = split
        doc.user_data["sent_id"] = s.sent_id
        yield doc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("--units", nargs="+", default=["papygreek"])
    ap.add_argument("--heldout", type=Path, default=ROOT / "corpus" / "heldout")
    ap.add_argument("--gpu-id", type=int, default=-1)
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--limit", type=int, default=0, help="tag only the first N sentences (testing)")
    a = ap.parse_args()
    import custom_functions  # noqa: F401  (registers greCy's components; scripts/ is on sys.path below)
    if a.gpu_id >= 0 and not spacy.prefer_gpu(a.gpu_id):
        print("no GPU found: tagging on CPU", flush=True)
    nlp = spacy.load(a.model)
    # lemmatizers, and the entity components (which may match on lemmas), are not needed
    skip = [n for n in nlp.pipe_names if any(x in n for x in ("lemmatizer", "ner", "entity", "span"))]
    print(f"pipeline {nlp.pipe_names}; left out: {skip}", flush=True)
    for u in a.units:
        t0 = time.time()
        docs = list(gold_docs(nlp.vocab, a.heldout / u / "gold.conllu"))
        if a.limit:
            docs = docs[:a.limit]
        db = DocBin(attrs=["ORTH", "SPACY", "TAG", "POS", "MORPH", "HEAD", "DEP", "SENT_START"],
                    store_user_data=True)
        with nlp.select_pipes(disable=skip):
            for doc in nlp.pipe(docs, batch_size=a.batch_size):
                # keep only our own user data (not the transformer's output, doc._.trf_data)
                doc.user_data = {k: v for k, v in doc.user_data.items() if isinstance(k, str)}
                db.add(doc)
        db.to_disk(a.heldout / u / "tagged.spacy")
        n = sum(len(d) for d in docs)
        print(f"{u}: {len(docs):,} sentences, {n:,} tokens tagged in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    main()

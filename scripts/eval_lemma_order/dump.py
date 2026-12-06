"""Run a greCy trf model on a UD test set (gold tokenization) and pickle per-token predictions."""
import pickle, sys, unicodedata as ud
import spacy
from spacy.tokens import Doc

model, conllu, out = sys.argv[1:4]
nlp = spacy.load(model)

sents = []
cur = []
for line in open(conllu, encoding="utf8"):
    line = line.rstrip("\n")
    if not line:
        if cur:
            sents.append(cur); cur = []
        continue
    if line.startswith("#"):
        continue
    c = line.split("\t")
    if "-" in c[0] or "." in c[0]:
        continue
    cur.append((c[1], c[2], c[3]))
if cur:
    sents.append(cur)

docs = [Doc(nlp.vocab, words=[w for w, _, _ in s]) for s in sents]
snap = {}
for name, proc in nlp.pipeline:
    docs = list(proc.pipe(docs, batch_size=32)) if hasattr(proc, "pipe") else [proc(d) for d in docs]
    if name == "lemmatizer":
        snap = [[t.lemma_ for t in d] for d in docs]
    print(name, "done", file=sys.stderr, flush=True)

rows = []
for s, d, lk in zip(sents, docs, snap):
    for (w, gl, gp), t, l in zip(s, d, lk):
        rows.append(dict(text=t.text, gold=gl, gold_pos=gp, pos=t.pos_, morph=t.morph.to_dict(),
                         lookup=l, final=t.lemma_))
pickle.dump(rows, open(out, "wb"))
print(len(rows), "tokens")

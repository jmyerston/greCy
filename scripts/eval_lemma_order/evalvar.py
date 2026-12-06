"""Compare lemmatizer orders on pickled predictions (see dump.py)."""
import glob, importlib, importlib.util, pickle, sys, unicodedata as ud
from collections import Counter, defaultdict

spec = importlib.util.spec_from_file_location("cf", str(__import__("pathlib").Path(__file__).resolve().parents[1] / "custom_functions.py"))
cf = importlib.util.module_from_spec(spec); spec.loader.exec_module(cf)

model, pkl, train_conllu = sys.argv[1:4]
pkgdir = glob.glob(str(__import__("pathlib").Path(importlib.util.find_spec(model).origin).parent / f"{model}-*"))[0] + "/"
N = lambda s: ud.normalize("NFC", s)

# training forms and a leak-free form->lemma table built from the training set only
train = defaultdict(Counter)
for line in open(train_conllu, encoding="utf8"):
    c = line.rstrip("\n").split("\t")
    if len(c) == 10 and c[0].isdigit():
        train[N(c[1])][N(c[2])] += 1
train_lookup = {w: c.most_common(1)[0][0] for w, c in train.items()}
train_lower = {}
for w, l in train_lookup.items():
    train_lower.setdefault(w.lower(), l)

rows = pickle.load(open(pkl, "rb"))

def make(**kw):
    m = cf.MorpheusLemmatizer(None, **kw)
    m.from_disk(pkgdir + "morpheus_lemmatizer")
    return m

propn = cf.PropnLemmatizer(None); propn.from_disk(pkgdir + "propn_lemmatizer")

class Morph:
    def __init__(self, d): self.d = d
    def get(self, k): return [self.d[k]] if k in self.d else []
    def to_dict(self): return dict(self.d)

class Tok:  # just enough of spacy.tokens.Token for PropnLemmatizer
    def __init__(self, r, lemma):
        self.text, self.pos_, self.morph, self.lemma_ = r["text"], r["pos"], Morph(r["morph"]), lemma

def run(m, lookup_fn, stats):
    out = []
    for r in rows:
        cur = lookup_fn(r)
        lemma = cur
        if m is not None and not (r["pos"] in cf._SKIP_POS or not any(c.isalpha() for c in r["text"])):
            new = m.choose(r["text"], r["pos"], Morph(r["morph"]), cur)
            if new:
                lemma = new
            else:
                stats["fallback"] += 1
                stats["fallback_ok"] += N(lemma) == N(r["gold"])
            stats["eligible"] += 1
        t = Tok(r, lemma)
        propn(type("D", (), {"__iter__": lambda self: iter([t])})())
        out.append(t.lemma_)
    return out

ship_lookup = lambda r: r["lookup"]
def leakfree_lookup(r):
    w = N(r["text"])
    return train_lookup.get(w) or train_lower.get(w.lower()) or r["text"]

variants = {
    "lookup table only": (None, ship_lookup),
    "current (lookup +2.0, trusted)": (make(), ship_lookup),
    "Morpheus first, no conventions": (make(morpheus_first=True, trust_seen_lookup=False), ship_lookup),
    "Morpheus first": (make(morpheus_first=True), ship_lookup),
    "Morpheus first, no train prior": (make(morpheus_first=True, prior_weight=0.0), ship_lookup),
    "[leak-free] current": (make(), leakfree_lookup),
    "[leak-free] Morpheus first, no conventions": (make(morpheus_first=True, trust_seen_lookup=False), leakfree_lookup),
    "[leak-free] Morpheus first": (make(morpheus_first=True), leakfree_lookup),
    "[leak-free] Morpheus first, no prior": (make(morpheus_first=True, prior_weight=0.0), leakfree_lookup),
}

seen = [N(r["text"]) in train for r in rows]
gold = [N(r["gold"]) for r in rows]
n_seen = sum(seen); n_unseen = len(rows) - n_seen
print(f"{model}: {len(rows)} tokens, {n_unseen} unseen in train ({100*n_unseen/len(rows):.1f}%)")
check = sum(N(r["final"]) == g for r, g in zip(rows, gold)) / len(rows)
print(f"  shipped pipeline as run: {100*check:.2f}")
print(f"  {'variant':44s} {'all':>6s} {'seen':>6s} {'unseen':>6s}  fallback (fires, % of eligible, its accuracy)")
for name, (m, fn) in variants.items():
    st = Counter()
    pred = run(m, fn, st)
    ok = [N(p) == g for p, g in zip(pred, gold)]
    a = 100 * sum(ok) / len(ok)
    s = 100 * sum(o for o, z in zip(ok, seen) if z) / n_seen
    u = 100 * sum(o for o, z in zip(ok, seen) if not z) / n_unseen
    fb = (f"{st['fallback']} ({100*st['fallback']/st['eligible']:.1f}%), {100*st['fallback_ok']/max(1,st['fallback']):.1f}% right"
          if m is not None else "")
    print(f"  {name:44s} {a:6.2f} {s:6.2f} {u:6.2f}  {fb}")
    pickle.dump(pred, open(f"{pkl}.{name.replace(' ', '_').replace('/', '')}.pred", "wb"))

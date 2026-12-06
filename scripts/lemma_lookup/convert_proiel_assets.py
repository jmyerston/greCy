"""Usage: convert_proiel_assets.py SRC_DIR DST_DIR lemma_mapping.tsv [canonical_dir] [lexica_dir]

Apply the PROIEL lemma conversion (lemma_mapping.tsv + canonical spelling) to greCy's own
UD-PROIEL assets (with restored punctuation and merged sentences)."""
import sys, re, collections, unicodedata as ud
from pathlib import Path
sys.path.insert(0, sys.argv[4] if len(sys.argv) > 4 else "../greCy-tools/lemma_lookup"); from canonical import Canonicalizer
canon = Canonicalizer.from_dir(Path(sys.argv[5] if len(sys.argv) > 5 else "../greCy-tools/data/lexica"))
N = lambda s: ud.normalize("NFC", s)
M = sys.argv[3]  # lemma_mapping.tsv from the PROIEL conversion
lem_map, form_map = {}, {}
for line in open(M, encoding="utf-8").read().splitlines()[1:]:
    c = line.split("\t")
    if len(c) < 4: continue
    m = re.search(r"\[form (.+?)\]", c[3])
    if m: form_map[(N(m.group(1)), N(c[0]))] = N(c[2])
    else: lem_map[(N(c[0]), c[1])] = N(c[2])
def alternation(l):
    if "(" not in l: return [l]
    return [re.sub(r"[()]", "", l), re.sub(r"\([^)]*\)", "", l)]
def spelling(l):
    cands = alternation(l)
    for c in cands:
        if canon.resolve(c).action == "exact": return c
    for c in cands:
        r = canon.resolve(c)
        if r.action in ("respell", "dialect"): return r.lemma
    return cands[0]
src, dst = Path(sys.argv[1]), Path(sys.argv[2]); dst.mkdir(parents=True, exist_ok=True)
st = collections.Counter()
for sp in ("train", "dev", "test"):
    out = []
    for line in open(src / f"grc_proiel-ud-{sp}.conllu", encoding="utf-8"):
        c = line.rstrip("\n").split("\t")
        if len(c) == 10 and c[0].isdigit() and c[3] != "PUNCT":
            old = N(c[2])
            new = form_map.get((N(c[1]), old)) or lem_map.get((old, c[3])) or spelling(old)
            st[(sp, "tokens")] += 1
            if new != old:
                st[(sp, "changed")] += 1
                c[2] = new
                if "ProielLemma=" not in c[9]:
                    c[9] = (c[9] + "|" if c[9] != "_" else "") + f"ProielLemma={old}"
                line = "\t".join(c) + "\n"
        out.append(line)
    open(dst / f"grc_proiel-ud-{sp}.conllu", "w", encoding="utf-8").writelines(out)
print(dict(st))

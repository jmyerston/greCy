"""Align UD-PROIEL dev/test tokens to GLAUx hand-annotated tokens, giving a second gold lemma
in GLAUx's (LSJ-style) convention. Output adds 'glaux_lemma' (None when unaligned) to the tagged JSON."""
import collections, gzip, json, sys, unicodedata as ud
sys.path.insert(0, '/home/user/work')
from build_pos_lookup import fold, normalize_lemma

G = sys.argv[1]
stream = []  # (fold, lemma, manual)
for p in sys.argv[2:6]:
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        for line in f:
            doc, sid, an, toks = line.rstrip('\n').split('\t', 3)
            if not (doc.startswith('0016-') or doc.startswith('0031-')):
                continue
            for t in toks.split('\x1f'):
                form, lemma, pt, art = t.split('\x1e')
                if art or not pt or pt[0] in 'uz':
                    continue
                if form.endswith('-'):
                    continue
                fo = fold(form)
                if not fo:
                    continue
                if form.startswith('-') and stream:
                    pf, pl, pm = stream[-1]
                    stream[-1] = (pf + fo, None, pm)
                    continue
                stream.append((fo, normalize_lemma(lemma), an == 'manual'))
            stream.append(('<s>', None, False))  # sentence break marker is skipped when matching
# remove markers but keep it simple: matching ignores boundaries
stream = [x for x in stream if x[0] != '<s>']
idx = collections.defaultdict(list)
for i in range(len(stream) - 3):
    idx[tuple(x[0] for x in stream[i:i + 4])].append(i)

for split in ('test', 'dev'):
    data = json.load(open(f'/home/user/work/proiel_{split}_tagged.json'))
    n_s = n_t = n_al = 0
    for s in data:
        toks = s['tokens']
        fl = [fold(t['form']) for t in toks]
        for t in toks:
            t['glaux_lemma'] = None
        n_s += 1; n_t += len(toks)
        keep = [i for i, x in enumerate(fl) if x]
        seq = [fl[i] for i in keep]
        if len(seq) < 4:
            continue
        for start in idx.get(tuple(seq[:4]), []):
            seg = stream[start:start + len(seq)]
            if [x[0] for x in seg] == seq and all(x[2] for x in seg):
                for i, x in zip(keep, seg):
                    toks[i]['glaux_lemma'] = x[1]
                n_al += 1
                break
    json.dump(data, open(f'/home/user/work/proiel_{split}_tagged.json', 'w'), ensure_ascii=False)
    print(split, 'sentences', n_s, 'aligned', n_al, 'tokens', n_t,
          'tokens with glaux lemma', sum(1 for s in data for t in s['tokens'] if t['glaux_lemma']))

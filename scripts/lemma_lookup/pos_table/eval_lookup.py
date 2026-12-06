"""Score lemma lookup variants on tagged UD-PROIEL tokens, against UD gold and GLAUx gold."""
import json, sys, unicodedata as ud
sys.path.insert(0, '/home/user/work')
from build_pos_lookup import normalize_form, UPOS2CLASS

split = sys.argv[1]
data = json.load(open(f'/home/user/work/proiel_{split}_tagged.json'))
toks = [t for s in data for t in s['tokens']]
train_forms = set()
for line in open('/home/user/data/UD_Ancient_Greek-PROIEL/grc_proiel-ud-train.conllu', encoding='utf-8'):
    c = line.split('\t')
    if len(c) > 2 and c[0].isdigit():
        train_forms.add(normalize_form(c[1]))

def lower1(f):
    return f[:1].lower() + f[1:]

class Pos:
    def __init__(self, path):
        d = json.load(open(path)); self.pos, self.form = d['pos'], d['form']
    def __call__(self, form, upos, use_pos=True):
        f = normalize_form(form); cls = UPOS2CLASS.get(upos)
        for g in (f, lower1(f)):
            if use_pos and cls and cls in self.pos.get(g, {}):
                return self.pos[g][cls]
        for g in (f, lower1(f)):
            if g in self.form:
                return self.form[g]
        return None

old = json.load(open('/mnt/project-files/lemmatizer/grc_lemma_lookup_eval.json'))
def old_lookup(form, upos):
    f = ud.normalize('NFC', form).replace('’', 'ʼ')
    return old.get(f) or old.get(lower1(f))

full = Pos(sys.argv[2]) if len(sys.argv) > 2 else None
ev = Pos('/home/user/work/pos_eval.json')
pooled = Pos('/home/user/work/pos_eval_pooled.json')
variants = {
    'Old eval table (form only)': lambda t: old_lookup(t['form'], t['upos']),
    'New table, form only': lambda t: ev(t['form'], t['upos'], use_pos=False),
    'New table, form+POS (gold POS)': lambda t: ev(t['form'], t['upos']),
    'New table, form+POS (predicted POS)': lambda t: ev(t['form'], t['pred_upos']),
    'No manual preference, form+POS (predicted POS)': lambda t: pooled(t['form'], t['pred_upos']),
    'No manual preference, form only': lambda t: pooled(t['form'], t['upos'], use_pos=False),
    'Shipped pipeline (leaky, reference)': lambda t: t['pipe_lemma'],
}
def acc(pairs):
    return 100 * sum(a == b for a, b in pairs) / max(1, len(pairs))
nfc = lambda s: ud.normalize('NFC', s) if s else s
rows = []
print(f'{split}: {len(toks)} tokens; GLAUx-aligned {sum(1 for t in toks if t.get("glaux_lemma"))}; '
      f'POS tagging accuracy (UPOS) {acc([(t["upos"], t["pred_upos"]) for t in toks]):.2f}, '
      f'class accuracy {acc([(UPOS2CLASS.get(t["upos"]), UPOS2CLASS.get(t["pred_upos"])) for t in toks]):.2f}')
print('| Variant | UD gold: all | unseen in train | covered % | GLAUx gold (aligned): all | unseen |')
print('|---|---|---|---|---|---|')
for name, fn in variants.items():
    pred = [(t, fn(t) or t['form']) for t in toks]
    cov = 100 * sum(1 for t in toks if fn(t)) / len(toks)
    a_all = acc([(nfc(p), nfc(t['lemma'])) for t, p in pred])
    uns = [(nfc(p), nfc(t['lemma'])) for t, p in pred if normalize_form(t['form']) not in train_forms]
    g = [(nfc(p), nfc(t['glaux_lemma'])) for t, p in pred if t.get('glaux_lemma')]
    gu = [(nfc(p), nfc(t['glaux_lemma'])) for t, p in pred if t.get('glaux_lemma') and normalize_form(t['form']) not in train_forms]
    print(f'| {name} | {a_all:.2f} | {acc(uns):.2f} | {cov:.1f} | {acc(g):.2f} | {acc(gu):.2f} |')
print(f'unseen tokens: {len(uns)}; GLAUx-aligned unseen: {len(gu)}')

import json, sys, spacy, unicodedata as ud
from spacy.tokens import Doc
sys.path.insert(0,'/home/user/work')
from build_pos_lookup import normalize_form, UPOS2CLASS
split=sys.argv[1]
data=json.load(open(f'proiel_{split}_tagged.json'))
nlp=spacy.load('grc_proiel_trf')
after=['morpheus_lemmatizer','propn_lemmatizer','attribute_ruler']
docs=[Doc(nlp.vocab, words=[ud.normalize('NFC',t['form']).replace('’','ʼ') for t in s['tokens']]) for s in data]
with nlp.select_pipes(disable=['lemmatizer']+after):
    docs=list(nlp.pipe(docs, batch_size=32))
lower1=lambda f: f[:1].lower()+f[1:]
ev=json.load(open('pos_eval.json')); old=json.load(open('/mnt/project-files/lemmatizer/grc_lemma_lookup_eval.json'))
def newl(form,upos,use_pos):
    f=normalize_form(form); c=UPOS2CLASS.get(upos)
    for g in (f,lower1(f)):
        if use_pos and c in ev['pos'].get(g,{}): return ev['pos'][g][c]
    for g in (f,lower1(f)):
        if g in ev['form']: return ev['form'][g]
    return form
def oldl(form,upos,_):
    return old.get(form) or old.get(lower1(form)) or form
res={}
for name,fn,up in [('old eval table',oldl,False),('new form only',newl,False),('new form+POS (predicted)',newl,True)]:
    out=[]
    for d in docs:
        d2=Doc(nlp.vocab).from_bytes(d.to_bytes())
        for tok in d2: tok.lemma_=fn(tok.text,tok.pos_,up)
        for p in after: d2=nlp.get_pipe(p)(d2)
        out.append([tok.lemma_ for tok in d2])
    res[name]=out
json.dump(res,open(f'pipe_{split}.json','w'),ensure_ascii=False)
print('done')

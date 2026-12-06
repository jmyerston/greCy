import sys, json, spacy, unicodedata as ud
from spacy.tokens import Doc
APOS='ʼ'
def read(path):
    sents=[];cur=[];sid=None
    for line in open(path,encoding='utf-8'):
        line=line.rstrip('\n')
        if line.startswith('# sent_id'): sid=line.split('=',1)[1].strip()
        elif not line: 
            if cur: sents.append((sid,cur)); cur=[]
        elif not line.startswith('#'):
            c=line.split('\t')
            if '-' in c[0] or '.' in c[0]: continue
            cur.append(dict(form=c[1],lemma=c[2],upos=c[3],xpos=c[4],feats=c[5]))
    if cur: sents.append((sid,cur))
    return sents
nlp=spacy.load('grc_proiel_trf')
for split in sys.argv[1:]:
    sents=read(f'/home/user/data/UD_Ancient_Greek-PROIEL/grc_proiel-ud-{split}.conllu')
    docs=[Doc(nlp.vocab, words=[ud.normalize('NFC',t['form']).replace('’',APOS) for t in toks]) for _,toks in sents]
    out=[]
    for (sid,toks),doc in zip(sents, nlp.pipe(docs, batch_size=32)):
        for t,tok in zip(toks,doc):
            t['pred_upos']=tok.pos_; t['pred_feats']=str(tok.morph); t['pipe_lemma']=tok.lemma_
        out.append({'sent_id':sid,'tokens':toks})
    json.dump(out, open(f'/home/user/work/proiel_{split}_tagged.json','w'), ensure_ascii=False)
    print(split,'done',flush=True)

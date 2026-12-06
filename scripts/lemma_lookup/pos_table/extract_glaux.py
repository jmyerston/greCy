# Run on the machine holding the GLAUx clone: dumps every sentence as one gzip TSV line
# doc_id, sentence id, analysis (manual|auto), then tokens form\x1elemma\x1epostag\x1eartificial joined by \x1f.
import os, gzip, glob, sys
from lxml import etree
from multiprocessing import Pool
SRC, OUT = sys.argv[1], sys.argv[2]
def work(f):
    dst = os.path.join(OUT, os.path.basename(f)[:-4] + '.tsv.gz')
    with gzip.open(dst, 'wt', encoding='utf-8') as out:
        for ev, s in etree.iterparse(f, tag='sentence'):
            toks = ['\x1e'.join((w.get('form',''), w.get('lemma',''), w.get('postag',''), w.get('artificial',''))) for w in s.iter('word')]
            out.write(f"{s.get('document_id')}\t{s.get('id')}\t{s.get('analysis')}\t" + '\x1f'.join(toks) + '\n')
            s.clear()
            while s.getprevious() is not None: del s.getparent()[0]
if __name__ == '__main__':
    with Pool(4) as p: p.map(work, glob.glob(os.path.join(SRC, '*.xml')))

"""Shared helpers for the held-out-author lemma test (scripts/heldout)."""
from __future__ import annotations

import gzip
import json
import re
import unicodedata as ud
from pathlib import Path

APOS = "ʼ"
APOS_VARIANTS = "’᾽᾿'‘"
GRAVE, ACUTE = "̀", "́"
ACCENTS = {"́", "̀", "͂"}
HERE = Path(__file__).resolve().parent


def nfc(s: str) -> str:
    return ud.normalize("NFC", s)


def normalize_form(w: str) -> str:
    """As build_pos_lookup.py (the GLAUx part of the lookup table): NFC; elision -> U+02BC;
    grave -> acute; a second (enclitic) accent dropped."""
    w = nfc(w.strip())
    if w and w[-1] in APOS_VARIANTS:
        w = w[:-1] + APOS
    w = w.replace("’", APOS)
    d = ud.normalize("NFD", w).replace(GRAVE, ACUTE)
    out, seen = [], False
    for c in d:
        if c in ACCENTS:
            if seen:
                continue
            seen = True
        out.append(c)
    return nfc("".join(out))


def normalize_lemma(l: str) -> str:
    return re.sub(r"\d+$", "", nfc(l.strip()).replace("’", APOS))


def fold(s: str) -> str:
    """For 5-gram matching: no diacritics, lowercase, final sigma folded, letters only."""
    s = "".join(c for c in ud.normalize("NFD", s) if not ud.combining(c)).lower().replace("ς", "σ")
    return re.sub(r"[^\w]", "", s)


def ngrams(words, n=5):
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def folded_words(forms):
    return [x for x in (fold(t) for t in forms) if x]


def load_units(path: Path | None = None) -> dict:
    d = json.loads((path or HERE / "units.json").read_text(encoding="utf-8"))
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ------------------------------------------------------------------------------- CoNLL-U
class Sentence:
    __slots__ = ("sent_id", "split", "comments", "rows")

    def __init__(self, sent_id, split, comments, rows):
        self.sent_id, self.split, self.comments, self.rows = sent_id, split, comments, rows

    @property
    def words(self):
        """Syntactic words (no multiword-token ranges, no empty nodes)."""
        return [r for r in self.rows if r[0].isdigit()]

    @property
    def ref(self) -> str:
        for r in self.words:
            for kv in r[9].split("|"):
                if kv.startswith("Ref="):
                    return kv[4:]
        return ""

    def ref_prefix(self) -> str:
        m = re.match(r"[A-Z]+", self.ref)
        return m.group(0) if m else "#"

    def text(self) -> str:
        return "".join(l for l in self.comments) + "".join("\t".join(r) + "\n" for r in self.rows) + "\n"


def read_conllu(path: Path, split: str = ""):
    comments, rows, sid = [], [], ""
    for line in open(path, encoding="utf-8"):
        if line.strip() == "":
            if rows:
                yield Sentence(sid, split, comments, rows)
            comments, rows, sid = [], [], ""
        elif line.startswith("#"):
            comments.append(line)
            if line.startswith("# sent_id"):
                sid = line.split("=", 1)[1].strip()
        else:
            rows.append(line.rstrip("\n").split("\t"))
    if rows:
        yield Sentence(sid, split, comments, rows)


def glaux_sentences(paths):
    """GLAUx dump: doc, sentence id, manual|auto, tokens form\\x1elemma\\x1epostag\\x1eartificial."""
    for p in paths:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                doc, sid, analysis, toks = line.rstrip("\n").split("\t", 3)
                words = [t.split("\x1e") for t in toks.split("\x1f")] if toks else []
                yield doc, sid, analysis, words


def read_table(path: Path) -> dict:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    return json.loads(path.read_text(encoding="utf-8"))


def find_table(d: Path, name: str) -> Path:
    for p in (d / f"grc_{name}.json", d / f"grc_{name}.json.gz"):
        if p.exists():
            return p
    raise FileNotFoundError(d / f"grc_{name}.json")


# ------------------------------------------------------------------------------- PapyGreek
# AGDT 2.0 part of speech (first postag place) -> UPOS; nouns with a capitalised lemma -> PROPN
AGDT_UPOS = {"n": "NOUN", "v": "VERB", "t": "VERB", "a": "ADJ", "d": "ADV", "l": "DET", "g": "PART",
             "c": "CCONJ", "r": "ADP", "p": "PRON", "m": "NUM", "i": "INTJ", "e": "INTJ", "u": "PUNCT"}
# Leiden sigla and other editorial marks in PapyGreek forms; {...} (editor's deletion) is removed whole
SIGLA = re.compile(r"[\[\]()<>〚〛⧙⧘❛❜|̣¯¨‧✕?*^\\/_;]")
KERAIA = ("ʹ", "ʹ", "ʹ")


def clean_papygreek_form(form: str) -> str:
    form = re.sub(r"\{[^}]*\}", "", form or "")
    return nfc(SIGLA.sub("", ud.normalize("NFD", form)))


def read_papygreek(root: Path):
    """Sentences of the PapyGreek treebanks (documentary/<series>/<file>.xml), editor-regularised
    layer (form_reg, lemma_reg, postag_reg), as CoNLL-U-like Sentences (split "test").
    Dropped: words not in Greek, gaps ([0] etc.), words with nothing left after removing the
    editorial sigla, annotation placeholders, and letter numerals (with or without keraia). Restored or expanded words are kept, without
    their brackets, and marked Restored=Yes in MISC; the homonym digits of lemmata are removed."""
    import xml.etree.ElementTree as ET
    for f in sorted(Path(root).rglob("*.xml")):
        t = ET.parse(f)
        meta = t.find("document_meta")
        tm = meta.get("tm_id", "") if meta is not None else ""
        for s in t.iter("sentence"):
            rows = []
            for w in s.iter("word"):
                raw = w.get("form_reg") or ""
                postag = w.get("postag_reg") or ""
                lemma = normalize_lemma(w.get("lemma_reg") or "")
                if (w.get("lang") or "grc") != "grc" or not raw or any(c.isdigit() for c in raw):
                    continue
                if raw.endswith(KERAIA) or postag[:1] == "m" and any(raw.endswith(k) for k in KERAIA):
                    continue
                form = clean_papygreek_form(raw)
                p = postag[:1]
                upos = AGDT_UPOS.get(p)
                if p == "u" or (not any(c.isalpha() for c in form) and form):
                    upos = "PUNCT"
                    lemma = form  # as in UD; PapyGreek writes "punc"
                if not form or not lemma:
                    continue
                if upos != "PUNCT" and not all(c.isalpha() or c == APOS for c in lemma):
                    continue  # annotation placeholders: |vac:?|, TO_ADD, =, truncated "μδ…"
                if upos == "NUM" and lemma == form and not any(ud.combining(c) for c in ud.normalize("NFD", form)):
                    continue  # letter numeral without keraia (ιη, κθ)
                if upos is None:
                    upos = "X"
                if upos == "NOUN" and lemma[:1].isupper():
                    upos = "PROPN"
                misc = [f"Ref={f.stem}"]
                if form != nfc(raw):
                    misc.append("Restored=Yes")
                rows.append([str(len(rows) + 1), form, lemma, upos, postag or "_", "_", "_", "_", "_",
                             "|".join(misc)])
            if rows:
                sid = f"{f.stem}-{s.get('id')}"
                yield Sentence(sid, "test", [f"# sent_id = {sid}\n", f"# tm_id = {tm}\n"], rows)

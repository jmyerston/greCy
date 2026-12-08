"""Build grc_lemma_redirect.json: lemma -> lemma, the rule file's decisions for lemmata that the
fallback steps can produce but that are not lemmata of the lookup table.

    python scripts/lemma_lookup/build_lemma_redirect.py --grecy-tools ../greCy-tools \
        [--glaux ../greCy-tools/data/glaux_bundle] [--extra scripts/lemma_lookup/redirect_extra_lemmas.txt]

greCy's tables follow greCy-tools' rule file (lemma_lookup/lemma_rules.yaml), but a form missing
from them gets its lemma from Morpheus or from the name rules, which know nothing of the rule file
(νεῶν -> νέα, Ἱερουσαλήμ, Δαυείδ, πλείων). The lemmatizer passes every such lemma through this
table (AncientGreekLemmatizer.rule_lemmatize), so it ends where the rule file sends it.

Candidates: every GLAUx lemma, the lemmata of the rule file's individual maps, and an extra list
(lemmata Morpheus gave in the held-out tests). A candidate becomes a key when the rule file decides
another lemma for it (open questions are left out) and it is not a value of the lookup table,
so a lemma the tables use is never redirected. Lemmata with Latin letters or digits are skipped.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from format_tables import dumps  # noqa: E402

TABLES = ROOT / "data" / "lookup_normalization"


def engine(tools: Path):
    sys.path.insert(0, str(tools / "lemma_lookup"))
    import lemma_rules as R
    import validate_lemmas as V
    lex = tools / "data" / "lexica"
    lsj = json.loads((lex / "lsj_xref.json").read_text(encoding="utf-8"))
    lt = json.loads((lex / "lsj_xref_text.json").read_text(encoding="utf-8"))
    lg = V.DictLogeion(lex / "logeion_check_cache.jsonl", lex / "logeion_cache.jsonl", online=False,
                       delay=1, budget=0, lsj=lsj, lsj_text=lt)
    lg.load_headwords(lex)
    lg.bailly_text = V.read_bailly_text(lex / "raw" / "eulexis" / "Bailly2020a.txt")
    lg.lsj_full = V.read_lsj_text(lex / "raw" / "eulexis" / "LSJ.1940-8.1.txt")
    rules = R.load_rules(R.RULES_PATH)
    return V.make_engine(lg, lex, rules), rules


def glaux_lemmas(d: Path):
    out = set()
    for f in sorted(d.glob("*.tsv.gz")):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) < 4:
                continue
            for tok in p[3].split("\x1f"):
                x = tok.split("\x1e")
                if len(x) > 1 and x[1]:
                    out.add(x[1])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--grecy-tools", type=Path, default=ROOT.parent / "greCy-tools")
    ap.add_argument("--glaux", type=Path, default=None, help="default: GRECY_TOOLS/data/glaux_bundle")
    ap.add_argument("--extra", type=Path, nargs="*", default=[HERE / "redirect_extra_lemmas.txt"])
    a = ap.parse_args()
    eng, rules = engine(a.grecy_tools)
    cands = glaux_lemmas(a.glaux or a.grecy_tools / "data" / "glaux_bundle")
    cands |= {r["lemma"] for r in rules.rules if r["kind"] == "map"}
    for f in a.extra:
        if f.exists():
            cands |= {l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}
    values = set(json.loads((TABLES / "grc_lemma_lookup.json").read_text(encoding="utf-8")).values())
    cands = {ud.normalize("NFC", c) for c in cands} - values
    out, rule_of = {}, {}
    for c in sorted(cands):
        if re.search(r"[A-Za-z0-9]", c):
            continue
        d = eng.decide_lemma(c)
        if d.is_open or d.lemma == c:
            continue
        out[c] = d.lemma
        rule_of[c] = d.rule
    (TABLES / "grc_lemma_redirect.json").write_text(dumps(out) + "\n", encoding="utf-8")
    with open(HERE / "lemma_redirect_rules.tsv", "w", encoding="utf-8") as f:
        f.write("lemma\tredirect\trule\n")
        for c in out:
            f.write(f"{c}\t{out[c]}\t{rule_of[c]}\n")
    print(f"{len(cands):,} candidates, {len(out):,} redirects")


if __name__ == "__main__":
    main()

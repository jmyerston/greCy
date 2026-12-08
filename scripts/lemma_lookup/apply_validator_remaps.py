"""Apply the lemma remaps decided by greCy-tools' lemma rules (validate_lemmas.py, lemma level).

    python scripts/lemma_lookup/apply_validator_remaps.py [remaps.tsv]

remaps.tsv (default validator_remaps_dec8.tsv, next to this script) lists, per table, a lemma, the
lemma the rules decide for it, and the rule that decided it: rows "gold" change the converted
UD-PROIEL gold (assets/UD_Ancient_Greek-PROIEL/*.conllu; the original PROIEL lemma is kept in MISC as
ProielLemma=), rows "lookup" the values of grc_lemma_lookup.json, rows "exc" the values of
grc_lemma_exc.json. The list of Dec 8 was produced after every open question of the review
(lemmatizer/xref-never/pending-gold-review.md) had been ruled, with the strict dictionary-link check;
βράχος, μέλαν, συβαρίζω, σίκα and ξ were left out (wrong homograph or noun reading, for review).
Idempotent.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from format_tables import dumps  # noqa: E402

TABLES = ROOT / "data" / "lookup_normalization"
GOLD = ROOT / "assets" / "UD_Ancient_Greek-PROIEL"


def load(path):
    maps = {"gold": {}, "lookup": {}, "exc": {}}
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
        maps[r["table"]][r["lemma"]] = r["new_lemma"]
    return maps


def apply_gold(m):
    n = 0
    for f in sorted(GOLD.glob("*.conllu")):
        lines = f.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            c = line.split("\t")
            if len(c) != 10 or c[2] not in m:
                continue
            old, new = c[2], m[c[2]]
            misc = [] if c[9] == "_" else c[9].split("|")
            orig = next((x[12:] for x in misc if x.startswith("ProielLemma=")), old)
            misc = [x for x in misc if not x.startswith("ProielLemma=")]
            if new != orig:
                misc.append(f"ProielLemma={orig}")
            c[2], c[9] = new, "|".join(misc) or "_"
            lines[i] = "\t".join(c)
            n += 1
        f.write_text("\n".join(lines), encoding="utf-8")
    return n


def main(path=HERE / "validator_remaps_dec8.tsv"):
    maps = load(path)
    p = TABLES / "grc_lemma_lookup.json"
    t = json.loads(p.read_text(encoding="utf-8"))
    n_look = 0
    for k, v in t.items():
        if v in maps["lookup"]:
            t[k] = maps["lookup"][v]
            n_look += 1
    p.write_text(dumps(dict(sorted(t.items()))) + "\n", encoding="utf-8")
    p = TABLES / "grc_lemma_exc.json"
    e = json.loads(p.read_text(encoding="utf-8"))
    n_exc = 0
    for pos, table in e.items():
        for k, vs in table.items():
            new = [maps["exc"].get(v, v) for v in vs]
            if new != vs:
                table[k] = new
                n_exc += 1
    p.write_text(dumps(e) + "\n", encoding="utf-8")
    n_gold = apply_gold(maps["gold"])
    print(f"lookup forms {n_look}, exception entries {n_exc}, gold tokens {n_gold}")


if __name__ == "__main__":
    main(*sys.argv[1:])

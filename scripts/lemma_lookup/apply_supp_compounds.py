"""Compounds of suppletive forms go under the compound present (ruling of Dec 8).

    python scripts/lemma_lookup/apply_supp_compounds.py

Ruling (El Enano, Dec 8): "Yes, as with the simple verbs" (greCy-tools lemma_rules.yaml
supp.compounds): προεῖδον -> προοράω, ὑπεῖπον -> ὑπολέγω, ἀποίσω -> ἀποφέρω. The compound present
must be an LSJ/Bailly headword; compounds without one stay as they are (open in the validator:
προαπεῖπον, προσαπεῖπον, προσεπεῖδον, ἀντιπροσεῖπον), and so do compounds no LSJ/Bailly entry links to
the compound present (ὑπεῖπον: LSJ ὑπαγορεύω; ἀντιπροεῖδον); παρεῖπον is pinned as its own lemma.
MAP = the validator's lemma-level remaps.
Applied to the lookup table, the exception table and the converted UD-PROIEL gold. Idempotent.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_tables import dumps  # noqa: E402

TABLE = ROOT / "data" / "lookup_normalization" / "grc_lemma_lookup.json"
EXC = ROOT / "data" / "lookup_normalization" / "grc_lemma_exc.json"
GOLD = ROOT / "assets" / "UD_Ancient_Greek-PROIEL"
MAP = {
    "προεῖδον": "προοράω",
    "προσεῖδον": "προσοράω",
    "προσοίσω": "προσφέρω",
    "συνεπεῖδον": "συνεφοράω",
    "ἀποίσω": "ἀποφέρω",
    "ἐγκατεῖδον": "ἐγκαθοράω",
    "ἐξεῖδον": "ἐξοράω",
    "ἐπικατεῖδον": "ἐπικαθοράω",
    "ὑποίσω": "ὑποφέρω",
    "ὑφεῖλον": "ὑφαιρέω",
}


def new_lemma(form, lemma):
    return MAP.get(lemma)


def main():
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    n = 0
    for k, v in t.items():
        new = new_lemma(k, v)
        if new and new != v:
            t[k] = new
            n += 1
    TABLE.write_text(dumps(dict(sorted(t.items()))) + "\n", encoding="utf-8")
    print("lookup table:", n)
    e = json.loads(EXC.read_text(encoding="utf-8"))
    n = 0
    for cls in e.values():
        for k, ls in cls.items():
            new = [new_lemma(k, x) or x for x in ls]
            if new != ls:
                cls[k] = list(dict.fromkeys(new))
                n += 1
    EXC.write_text(dumps(e) + "\n", encoding="utf-8")
    print("exception table:", n)
    for p in sorted(GOLD.glob("*.conllu")):
        out, c = [], 0
        for line in open(p, encoding="utf-8"):
            x = line.rstrip("\n").split("\t")
            if len(x) == 10 and x[0].isdigit():
                new = new_lemma(x[1], x[2])
                if new and new != x[2]:
                    misc = [m for m in x[9].split("|") if m != "_"]
                    if not any(m.startswith("ProielLemma=") for m in misc):
                        misc.append(f"ProielLemma={x[2]}")
                    misc = [m for m in misc if m != f"ProielLemma={new}"]
                    x[9] = "|".join(misc) or "_"
                    x[2] = new
                    c += 1
                    line = "\t".join(x) + "\n"
            out.append(line)
        p.write_text("".join(out), encoding="utf-8")
        print(p.name, c)


if __name__ == "__main__":
    main()

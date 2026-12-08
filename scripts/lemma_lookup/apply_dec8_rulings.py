"""Per-lemma rulings of Dec 8 (no general rule; pins/maps ind.* in greCy-tools lemma_rules.yaml).

    python scripts/lemma_lookup/apply_dec8_rulings.py

Changes: χίλιος -> χίλιοι, ὄνειρον -> ὄνειρος, πλεόνως -> πλείων.
Kept as own lemmata (πιπράσκω, ἐπιλανθάνω, δεκατέσσαρες, πραΰς, ἐπενδύω, Φθιώτης, μεσότοιχον,
μητρολῴας, πατρολῴας, πρεσβῦτις, προσκέπτομαι, Ἀρεοπαγίτης, πρῶτος); where the table or the gold
filed their forms under the cross-referenced word, they are brought back:
  * πρῶτος: forms in πρωτ- (not πρώτιστος, not Πρωτεύς) under πρότερος -> πρῶτος;
  * πραΰς: forms in πραυ-/πραει- under πρᾶος -> πραΰς (as the gold has πραεῖς, πραΰς);
  * ἐπενδύω: forms in ἐπενδυ- (not the present ἐπενδυν-) under ἐπενδύνω -> ἐπενδύω.
Gold (converted UD-PROIEL): the original lemma goes to ProielLemma= when none is recorded; a
ProielLemma= equal to the new lemma is dropped. Idempotent.
"""
import json
import sys
import unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_tables import dumps  # noqa: E402

TABLE = ROOT / "data" / "lookup_normalization" / "grc_lemma_lookup.json"
GOLD = ROOT / "assets" / "UD_Ancient_Greek-PROIEL"
MAPS = {"χίλιος": "χίλιοι", "ὄνειρον": "ὄνειρος", "πλεόνως": "πλείων"}


def fold(s):
    return "".join(c for c in ud.normalize("NFD", s) if not ud.combining(c)).lower()


def kept(form, lemma):
    """The kept lemma a form filed under a cross-referenced word goes back to, or None."""
    f = fold(form)
    if lemma == "πρότερος" and f.startswith("πρωτ") and not f.startswith(("πρωτιστ", "πρωτισθ", "πρωτεω")):
        return "πρῶτος"
    if lemma == "πρᾶος" and f.startswith(("πραυ", "πραει")):
        return "πραΰς"
    if lemma == "ἐπενδύνω" and f.startswith("επενδυ") and not f.startswith("επενδυν"):
        return "ἐπενδύω"
    return None


def new_lemma(form, lemma):
    return MAPS.get(lemma) or kept(form, lemma)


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

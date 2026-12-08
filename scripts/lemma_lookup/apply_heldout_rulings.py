"""Apply the rulings on the held-out disagreements (Dec 8) to the tables and the PROIEL gold.

    python scripts/lemma_lookup/apply_heldout_rulings.py

1. heldout_rulings_dec8.tsv (next to this script) lists the lemmata that greCy-tools' rule file
   (lemma_rules.yaml) now remaps through the new rules: degree.positive (comparatives and
   superlatives under the positive, as the gold has them), ind.iones/ind.paiones (Ἴωνες, Παίονες),
   ind.hierousalem/ind.mariam (Ἱεροσόλυμα, Μαρία), ind.daueid/ind.hesaias/ind.iskariotes,
   ind.epeiromai (ἐπέρομαι), ind.saddoukaios (Σαδδουκαῖοι), ind.chraomai (χράω), ind.pleonōs
   (πολύς). Applied with apply_validator_remaps.py.
2. Gold tokens that break earlier rulings: εἶμι forms filed under ἔρχομαι (ProielLemma=εἶμι) go
   back to εἶμι (ind.eimi); the adverb μακράν keeps its own lemma (adv.nominal), in the gold and
   as a lemma_exc "adv" entry.
Idempotent.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_validator_remaps as A  # noqa: E402
from format_tables import dumps  # noqa: E402

ADV_OWN = {"μακράν": "μακράν"}


def gold_extras():
    n = {"εἶμι": 0, "μακράν": 0}
    for f in sorted(A.GOLD.glob("*.conllu")):
        lines = f.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            c = line.split("\t")
            if len(c) != 10 or not c[0].isdigit():
                continue
            misc = [] if c[9] == "_" else c[9].split("|")
            if c[2] == "ἔρχομαι" and "ProielLemma=εἶμι" in misc:
                c[2] = "εἶμι"
                misc = [x for x in misc if x != "ProielLemma=εἶμι"]
                n["εἶμι"] += 1
            elif c[3] == "ADV" and A_norm(c[1]) in ADV_OWN and c[2] != ADV_OWN[A_norm(c[1])]:
                if not any(x.startswith("ProielLemma=") for x in misc):
                    misc.append(f"ProielLemma={c[2]}")
                c[2] = ADV_OWN[A_norm(c[1])]
                n["μακράν"] += 1
            else:
                continue
            c[9] = "|".join(misc) or "_"
            lines[i] = "\t".join(c)
        f.write_text("\n".join(lines), encoding="utf-8")
    return n


def A_norm(form):
    import unicodedata as ud
    s = ud.normalize("NFD", form).replace("̀", "́")
    return ud.normalize("NFC", s)


def exc_extras():
    p = A.TABLES / "grc_lemma_exc.json"
    e = json.loads(p.read_text(encoding="utf-8"))
    adv = e.setdefault("adv", {})
    for form, lemma in ADV_OWN.items():
        adv[form] = [lemma]
    p.write_text(dumps(e) + "\n", encoding="utf-8")


if __name__ == "__main__":
    A.main(HERE / "heldout_rulings_dec8.tsv")
    print("gold:", gold_extras())
    exc_extras()

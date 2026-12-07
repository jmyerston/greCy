"""Apply the Dec 2026 pronoun rulings to the lemma lookup table and the converted UD-PROIEL gold.

    python scripts/lemma_lookup/apply_pronoun_rulings.py

Rulings:
  * the personal pronouns follow Morpheus: plural (and dual) forms are lemmatized under the singular,
    ἐγώ and σύ, never ἡμεῖς / ὑμεῖς (Dec 7 ruling; supersedes the earlier ἡμεῖς / ὑμεῖς ruling);
  * the indefinite pronoun is τις, the interrogative τίς (Logeion's parse).
Lookup table: every value ἡμεῖς / ὑμεῖς becomes ἐγώ / σύ. A τίς form whose first vowel carries an acute or circumflex is interrogative (τίς, τί, τίνος,
τέῳ); unaccented, grave or later accents are indefinite (τις, τι, τινός, τὶς, τευ).
Gold: lemmata ἡμεῖς / ὑμεῖς become ἐγώ / σύ (a ProielLemma= equal to the new lemma is dropped);
τίς with PronType=Ind or PROIEL tag Px (indefinite) becomes τις, the original lemma kept as ProielLemma=,
as the PROIEL conversion does. Idempotent.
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
MORPHEUS = {"ἡμεῖς": "ἐγώ", "ὑμεῖς": "σύ"}


def first_vowel_accented(form):
    d = ud.normalize("NFD", form)
    i = next((j for j, c in enumerate(d) if c.lower() in "αεηιουω"), None)
    if i is None:
        return False
    j = i + 1
    marks = ""
    while j < len(d) and ud.combining(d[j]):
        marks += d[j]
        j += 1
    if not marks and j < len(d) and d[j].lower() in "ιυ":  # diphthong: accent on its second letter
        k = j + 1
        while k < len(d) and ud.combining(d[k]):
            marks += d[k]
            k += 1
    return "́" in marks or "͂" in marks


def main():
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    n = {"plural": 0, "indefinite": 0}
    for k, v in t.items():
        if v in MORPHEUS:
            t[k] = MORPHEUS[v]
            n["plural"] += 1
        elif v == "τίς" and not first_vowel_accented(k):
            t[k] = "τις"
            n["indefinite"] += 1
    TABLE.write_text(dumps(dict(sorted(t.items()))) + "\n", encoding="utf-8")
    print("lookup table:", n)
    for p in sorted(GOLD.glob("*.conllu")):
        out, c = [], {"plural": 0, "indefinite": 0}
        for line in open(p, encoding="utf-8"):
            x = line.rstrip("\n").split("\t")
            if len(x) == 10 and x[0].isdigit():
                feats = dict(kv.split("=", 1) for kv in x[5].split("|") if "=" in kv)
                new = key = None
                if x[2] in MORPHEUS:
                    new = MORPHEUS[x[2]]
                    x[9] = "|".join(m for m in x[9].split("|") if m != f"ProielLemma={new}") or "_"
                    x[2] = new
                    c["plural"] += 1
                    line = "\t".join(x) + "\n"
                elif x[2] == "τίς" and (feats.get("PronType") == "Ind" or x[4] == "Px"):
                    new, key = "τις", "indefinite"
                if new and key == "indefinite":
                    if "ProielLemma=" not in x[9]:
                        x[9] = (x[9] + "|" if x[9] != "_" else "") + f"ProielLemma={x[2]}"
                    x[2] = new
                    c[key] += 1
                    line = "\t".join(x) + "\n"
            out.append(line)
        p.write_text("".join(out), encoding="utf-8")
        print(p.name, c)


if __name__ == "__main__":
    main()

"""Apply the Dec 2026 pronoun rulings to the lemma lookup table and the converted UD-PROIEL gold.

    python scripts/lemma_lookup/apply_pronoun_rulings.py

Rulings (Logeion's parse, as in the lemma rule file of greCy-tools):
  * the plural personal pronouns are their own lemmata: ἡμεῖς (not ἐγώ), ὑμεῖς (not σύ);
    the dual (νῶι, σφῶι) is left under ἐγώ / σύ;
  * the indefinite pronoun is τις, the interrogative τίς.
Lookup table: a form is plural when, without diacritics and an optional crasis κ/χ/τ, it begins with
ημ/υμ/αμμ/υμμ (Attic, Ionic, Aeolic) or is a Doric plural (ἁμίν, ἁμῶν, ἁμέ); κἠμέ, κἠμοί (καὶ ἐμέ) stay
singular. A τίς form whose first vowel carries an acute or circumflex is interrogative (τίς, τί, τίνος,
τέῳ); unaccented, grave or later accents are indefinite (τις, τι, τινός, τὶς, τευ).
Gold: lemmata ἐγώ/σύ with Number=Plur, and τίς with PronType=Ind or PROIEL tag Px (indefinite); the original lemma is kept as
ProielLemma=, as the PROIEL conversion does. Idempotent.
"""
import json
import re
import sys
import unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_tables import dumps  # noqa: E402

TABLE = ROOT / "data" / "lookup_normalization" / "grc_lemma_lookup.json"
GOLD = ROOT / "assets" / "UD_Ancient_Greek-PROIEL"
PLURAL = {"ἐγώ": "ἡμεῖς", "σύ": "ὑμεῖς"}


def fold(s):
    return "".join(c for c in ud.normalize("NFD", s) if not ud.combining(c)).lower().replace("’", "").replace("ʼ", "")


def is_plural(form):
    f = fold(form)
    if re.match(r"^κημ(ε|οι)$", f):  # κἠμέ, κἠμοί = καὶ ἐμέ, καὶ ἐμοί
        return False
    return bool(re.match(r"^[κχτ]?(ημ|υμ|αμμ|υμμ)", f) or re.match(r"^(αμιν?|αμων|αμε)$", f))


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
        if v in PLURAL and is_plural(k):
            t[k] = PLURAL[v]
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
                new = None
                if x[2] in PLURAL and feats.get("Number") == "Plur":
                    new, key = PLURAL[x[2]], "plural"
                elif x[2] == "τίς" and (feats.get("PronType") == "Ind" or x[4] == "Px"):
                    new, key = "τις", "indefinite"
                if new:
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

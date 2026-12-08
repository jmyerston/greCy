"""Lookup-table fixes of Dec 8: ethnics, adjectives and other words filed under a place name.

    python scripts/lemma_lookup/apply_place_ethnic_fixes.py [--tables data/lookup_normalization]

The lookup table had forms of an ethnic or adjective under the place it derives from (Μαιναλίη ->
Μαίναλον, Βουπρασιεῖς -> Βουπράσιον, Ῥηγίνοις -> Ῥήγιον), a few common nouns or other names under
a name (ὦλάφιον -> Ἐλάφιον, Χρυσάριον -> Χρύσιον, Διόσκορος -> Διόσκοροι) and one misspelt lemma
(Ἠλεκτρύον). place_ethnic_fixes.tsv lists each form, its old and its new lemma and the reason. The new
lemma is the dictionary headword (LSJ, then Bailly) where one exists, otherwise the nominative of
the form itself. A form whose lemma is no longer the old one is reported and left alone, so the
script can be run again.
"""
import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tables", type=Path, default=HERE.parents[1] / "data" / "lookup_normalization")
    ap.add_argument("--fixes", type=Path, default=HERE / "place_ethnic_fixes.tsv")
    a = ap.parse_args()
    path = a.tables / "grc_lemma_lookup.json"
    table = json.loads(path.read_text(encoding="utf-8"))
    changed = 0
    with open(a.fixes, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            form, old, new = row["form"], row["old_lemma"], row["new_lemma"]
            if table.get(form) == new:
                continue
            if table.get(form) != old:
                print(f"skipped {form}: lemma is {table.get(form)!r}, not {old!r}")
                continue
            table[form] = new
            changed += 1
    path.write_text(json.dumps(table, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{changed} forms changed in {path}")


if __name__ == "__main__":
    main()

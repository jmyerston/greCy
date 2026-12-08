"""NT names written with itacistic ει take the standard ι as lemma (ruling, 8 Dec 2026: Βενιαμείν ->
Βενιαμίν, Ἐλιακείμ -> Ἐλιακίμ, Μελχεί -> Μελχί ...), as the gold already did for Δαυίδ, Πιλᾶτος,
Ἠλίας. Greek names whose ει is genuine (Καισάρεια, Ἀντιόχεια, Θυάτειρα) are not touched.

    python scripts/lemma_lookup/apply_nt_itacism.py

Applies nt_itacism_dec8.tsv (gold, lookup, exc) with apply_validator_remaps.py and respells the
known-name index (grc_lemma_index.json). Rule file: greCy-tools ind.nt_itacism.* maps. Idempotent.
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_validator_remaps as A  # noqa: E402
from format_tables import dumps  # noqa: E402

if __name__ == "__main__":
    tsv = HERE / "nt_itacism_dec8.tsv"
    A.main(tsv)
    m = {r["lemma"]: r["new_lemma"] for r in csv.DictReader(open(tsv, encoding="utf-8"), delimiter="\t")}
    p = A.TABLES / "grc_lemma_index.json"
    idx = json.loads(p.read_text(encoding="utf-8"))
    names = list(dict.fromkeys(m.get(n, n) for n in idx["propn"]))
    print(f"index: {len(idx['propn']) - len(names)} names merged")
    idx["propn"] = names
    p.write_text(dumps(idx) + "\n", encoding="utf-8")

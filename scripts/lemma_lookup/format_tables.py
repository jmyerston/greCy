"""Write greCy's lookup tables in a readable layout: one entry per line, UTF-8 Greek (no \\u escapes).

    python scripts/lemma_lookup/format_tables.py data/lookup_normalization/grc_*.json

The outer two levels are expanded and anything deeper stays on one line, e.g.
    {
      "λόγου": "λόγος",
    }
    {
      "propn": {
        "Διός": ["Ζεύς"],
    ...
lemma_lookup and lexeme_norm are sorted by form; the other tables keep their order (rule order matters).
A .json.gz argument is written out as plain .json and the .gz removed.
"""
import gzip
import json
import sys
from pathlib import Path

SORTED = ("lemma_lookup", "lexeme_norm")


def dumps(obj, depth=0):
    if depth >= 2 or not isinstance(obj, (dict, list)) or not obj:
        return json.dumps(obj, ensure_ascii=False)
    pad, inner = "  " * depth, "  " * (depth + 1)
    if isinstance(obj, dict):
        items = [f"{inner}{json.dumps(k, ensure_ascii=False)}: {dumps(v, depth + 1)}" for k, v in obj.items()]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    items = [inner + dumps(v, depth + 1) for v in obj]
    return "[\n" + ",\n".join(items) + "\n" + pad + "]"


def main(paths):
    for p in map(Path, paths):
        data = json.loads(gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_text(encoding="utf-8"))
        if any(t in p.name for t in SORTED):
            data = dict(sorted(data.items()))
        out = p.with_suffix("") if p.suffix == ".gz" else p
        out.write_text(dumps(data) + "\n", encoding="utf-8")
        assert json.loads(out.read_text(encoding="utf-8")) == data
        if out != p:
            p.unlink()
        print(out, out.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1:])

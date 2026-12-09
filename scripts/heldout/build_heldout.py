"""Build the lemma tables of the held-out-author test: for each held-out unit (author or text), the
shipped tables with that unit taken out.

    python scripts/heldout/build_heldout.py --units nt herodotus ptnk \
        --glaux GRECY_TOOLS/data/glaux_bundle --grecy-tools GRECY_TOOLS

For each unit U this writes corpus/heldout/U/:
  gold.conllu    every UD-PROIEL sentence of U (train, dev and test; "# split = ..." says which),
                 or, for a unit with "treebank" (PTNK), every sentence of that treebank, lemmata
                 normalized to greCy's spelling with "normalize_gold" (original kept as RawLemma=)
  train.conllu   UD-PROIEL train without U and without any sentence sharing a word 5-gram with U
                 (quotations, synoptic parallels); the Morpheus and proper-noun tables learn from it
  tables/        grc_lemma_lookup.json, grc_lemma_exc.json, grc_lemma_index.json,
                 grc_lemma_rules.json, grc_lemma_rules_groups.json
  build.json     what was removed

The shipped lookup table is built from (1) GLAUx, (2) an earlier greCy table and (3) the converted
UD-PROIEL training split, then corrected by hand following the lemma policy (δεῖ, ἱερόν ...). To keep
those corrections, the held-out table is derived from the shipped one rather than rebuilt:

  * GLAUx without U: U's documents (units.json "glaux_docs") and every GLAUx sentence sharing a word
    5-gram with U's UD sentences (quotations, e.g. Church Fathers quoting the NT) are removed;
  * a form attested in the UD training split outside U keeps its shipped lemma, unless U decided the
    majority, in which case the majority without U is used;
  * otherwise a form attested in GLAUx outside U keeps its shipped lemma, unless U decided the GLAUx
    majority; then the majority lemma without U is used, in the table's convention (the shipped lemma
    most often given to forms whose GLAUx lemma it is);
  * a form attested only in U (UD or GLAUx) is dropped;
  * a form in neither source (it came from the earlier table) is kept unless it occurs in U.

The proper-noun tables are rebuilt with greCy-tools' lemma_lookup/grecy_tables/build_propn_rule_tables.py
from train.conllu and the held-out lookup table; lemma_exc entries of other parts of speech (policy, e.g.
ἱερόν) are kept as shipped. Nothing here changes the shipped tables.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (folded_words, find_table, glaux_sentences, load_units, ngrams, nfc,  # noqa: E402
                    normalize_form, normalize_lemma, read_conllu, read_papygreek, read_table)

ROOT = Path(__file__).resolve().parents[2]

SPLITS = ("train", "dev", "test")
SKIP_TAGS = ("u", "z", "x", "-")
AGDT_POS = set("nvtamplrdgcbie")


def choose(lemmas: dict):
    """build_pos_lookup.py's choice: the most frequent hand-annotated lemma, else the most frequent
    automatic one. lemmas: {lemma: [manual, auto]}."""
    items = [(l, v) for l, v in lemmas.items() if v[0] or v[1]]
    if not items:
        return None
    if any(v[0] for _, v in items):
        return max(items, key=lambda kv: (kv[1][0], kv[1][1], kv[0]))[0]
    return max(items, key=lambda kv: (kv[1][1], kv[0]))[0]


def majority(c: collections.Counter):
    return max(c.items(), key=lambda kv: (kv[1], kv[0]))[0] if c else None


def write_conllu(path: Path, sentences, with_split=False):
    with open(path, "w", encoding="utf-8") as f:
        for x in sentences:
            f.write((f"# split = {x.split}\n" if with_split else "") + x.text())


def lower_first(w: str) -> str:
    return w[:1].lower() + w[1:]


def read_gold_map(path: Path | None):
    """Headword decisions for another treebank's lemmata, from greCy-tools' validator
    (validate_lemmas.py --conllu ... : review.tsv). Rows with verdict "remap" are used: with a form,
    for that (form, lemma); without, for the lemma (and UPOS, when given)."""
    by_form, by_lemma = {}, {}
    if not path or not path.exists():
        if path:
            print(f"no gold map at {path}: headwords of the other treebank are left as they are", flush=True)
        return by_form, by_lemma
    import csv
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row.get("verdict") != "remap" or not row.get("proposed_lemma"):
                continue
            lem, new, form, upos = (nfc(row.get(k) or "") for k in ("current_lemma", "proposed_lemma", "form", "upos"))
            if form:
                by_form[(normalize_form(form), lem)] = new  # the validator writes forms grave -> acute
            else:
                by_lemma[(lem, upos)] = new
    print(f"gold map {path}: {len(by_form):,} form and {len(by_lemma):,} lemma decisions", flush=True)
    return by_form, by_lemma


MORPHEUS_PRONOUNS = {"ἡμεῖς": "ἐγώ", "ὑμεῖς": "σύ"}  # ruling, Dec 7: personal pronouns as Morpheus


def normalize_gold(sentences, canon, redirect_path: Path, gold_map=({}, {})) -> dict:
    """Bring another treebank's lemmata to greCy's convention, in place: the headword decisions of
    the gold map (the lemma rule file, through greCy-tools' validator), then canonical spelling
    (LSJ > Bailly > LGPN), proper names capitalised and in their convention spelling (Attic, as
    Logeion); ἡμεῖς / ὑμεῖς -> ἐγώ / σύ, as Morpheus. The original lemma is kept in MISC as RawLemma=. Without a gold map, headword choices
    (e.g. εἶπον vs λέγω, γίνομαι vs γίγνομαι) stay as the treebank has them."""
    by_form, by_lemma = gold_map
    redirect = {}
    if redirect_path.exists():
        for line in redirect_path.read_text(encoding="utf-8").splitlines()[1:]:
            if line.strip():
                src, dst = line.split("\t")[:2]
                redirect[nfc(src)] = nfc(dst)
    st = collections.Counter()
    for x in sentences:
        for r in x.words:
            raw = nfc(r[2])
            new = (by_form.get((normalize_form(r[1]), raw)) or by_lemma.get((raw, r[3])) or by_lemma.get((raw, ""))
                   or raw)
            new = MORPHEUS_PRONOUNS.get(new, new)
            if new != raw:
                st["headword_from_map"] += 1
            new = canon.spelling(new)
            if r[3] == "PROPN":
                if raw[:1].isupper() and new[:1].islower():
                    new = raw
                if new[:1].islower():
                    new = new[:1].upper() + new[1:]
                new = redirect.get(new, new)
            st["tokens"] += 1
            if new != raw:
                st["changed"] += 1
                r[2] = new
                r[9] = (r[9] + "|" if r[9] != "_" else "") + f"RawLemma={raw}"
    return dict(st)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--units", nargs="+", default=["papygreek"])
    ap.add_argument("--units-file", type=Path)
    ap.add_argument("--ud-dir", type=Path, default=ROOT / "assets" / "UD_Ancient_Greek-PROIEL")
    ap.add_argument("--ud-prefix", default="grc_proiel-ud")
    ap.add_argument("--tables", type=Path, default=ROOT / "data" / "lookup_normalization")
    ap.add_argument("--glaux", nargs="+", default=[], type=Path,
                    help="GLAUx dump: *.tsv.gz files or a folder holding them (greCy-tools data/glaux_bundle)")
    ap.add_argument("--grecy-tools", type=Path, required=True,
                    help="greCy-tools checkout (lemma_lookup/canonical.py, data/lexica)")
    ap.add_argument("--out", type=Path, default=ROOT / "corpus" / "heldout")
    ap.add_argument("--gold-maps", type=Path,
                    help="folder holding validate_UNIT/review.tsv: greCy-tools' validator run on "
                         "corpus/heldout/UNIT/gold_raw.conllu (headword decisions for another treebank's "
                         "lemmata; optional, a missing file is reported and skipped)")
    a = ap.parse_args()
    t0 = time.time()
    a.glaux = [f for p in a.glaux for f in (sorted(p.glob("*.tsv.gz")) if p.is_dir() else [p])]
    units = load_units(a.units_file)
    for u in a.units:
        if u not in units:
            sys.exit(f"unknown unit {u!r}; known: {', '.join(units)}")
    tables_tools = a.grecy_tools / "lemma_lookup" / "grecy_tables"
    sys.path.insert(0, str(a.grecy_tools / "lemma_lookup"))
    sys.path.insert(0, str(tables_tools))
    from canonical import Canonicalizer  # noqa
    from format_tables import dumps  # noqa
    attic = tables_tools / "grc_propn_attic.tsv"
    lexica = a.grecy_tools / "data" / "lexica"
    canon = Canonicalizer.from_dir(lexica)

    # ---- UD: gold sentences of each unit, training split without them ----
    sents = {s: list(read_conllu(a.ud_dir / f"{a.ud_prefix}-{s}.conllu", s)) for s in SPLITS}
    gold, grams, short = {}, {}, {}
    norm_stats = {}
    for u in a.units:
        refs = set(units[u].get("ud_refs") or [])
        if units[u].get("format") == "papygreek":
            gold[u] = list(read_papygreek(ROOT / units[u]["source"]))
        elif units[u].get("treebank"):  # another treebank: all its sentences are gold
            tb = ROOT / units[u]["treebank"]
            gold[u] = [x for s in SPLITS for x in read_conllu(tb / f"{units[u]['prefix']}-{s}.conllu", s)
                       if not refs or x.ref_prefix() in refs]
        else:
            gold[u] = [x for s in SPLITS for x in sents[s] if x.ref_prefix() in refs]
        if not gold[u]:
            sys.exit(f"unit {u}: no gold sentence found")
        if units[u].get("normalize_gold"):
            d = a.out / u
            d.mkdir(parents=True, exist_ok=True)
            with open(d / "gold_raw.conllu", "w", encoding="utf-8") as f:  # input for the validator
                for x in gold[u]:
                    f.write(x.text())
            gm = read_gold_map(a.gold_maps / f"validate_{u}" / "review.tsv" if a.gold_maps else None)
            norm_stats[u] = normalize_gold(gold[u], canon, attic, gm)

    # ---- units with no overlap with the tables (PapyGreek): shipped tables as they are ----
    for u in [u for u in a.units if units[u].get("rebuild") is False]:
        d = a.out / u
        tdir = d / "tables"
        if tdir.exists():
            shutil.rmtree(tdir)
        tdir.mkdir(parents=True)
        for t in ("lemma_lookup", "lemma_exc", "lemma_index", "lemma_rules", "lemma_rules_groups"):
            src = find_table(a.tables, t)
            shutil.copy(src, tdir / src.name)
        write_conllu(d / "gold.conllu", gold[u], with_split=True)
        write_conllu(d / "train.conllu", sents["train"])
        st = {"tables": "shipped (no rebuild: the unit shares no text with them)",
              "gold_sentences": len(gold[u]), "gold_tokens": sum(len(x.words) for x in gold[u]),
              "train_sentences": len(sents["train"])}
        if u in norm_stats:
            st["gold_lemmas_normalized"] = norm_stats[u]["changed"]
            st["gold_headwords_from_map"] = norm_stats[u].get("headword_from_map", 0)
        info = {"unit": u, **units[u], "stats": st}
        (d / "build.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(u, json.dumps(st, ensure_ascii=False), flush=True)
    a.units = [u for u in a.units if units[u].get("rebuild") is not False]
    if not a.units:
        print(f"done in {time.time() - t0:.0f}s")
        return
    if not a.glaux:
        sys.exit("no GLAUx files given (--glaux): needed to rebuild the tables")
    for u in a.units:
        g, sh = set(), set()
        for x in gold[u]:
            fw = folded_words(r[1] for r in x.words)
            if len(fw) >= 5:
                g |= ngrams(fw)
            elif fw:
                sh.add(tuple(fw))
        grams[u], short[u] = g, sh

    def overlaps(u, fw):
        return (len(fw) >= 5 and not grams[u].isdisjoint(ngrams(fw))) or (len(fw) < 5 and tuple(fw) in short[u])

    train_full = collections.defaultdict(collections.Counter)
    train_non = {u: collections.defaultdict(collections.Counter) for u in a.units}
    train_keep = {u: [] for u in a.units}
    stats = {u: collections.Counter() for u in a.units}
    gold_ids = {u: {id(x) for x in gold[u]} for u in a.units}
    for x in sents["train"]:
        toks = [(nfc(r[1]), nfc(r[2])) for r in x.words]
        for w, l in toks:
            train_full[w][l] += 1
        fw = folded_words(w for w, _ in toks)
        for u in a.units:
            if id(x) in gold_ids[u]:
                stats[u]["ud_train_sentences_of_unit"] += 1
                continue
            if overlaps(u, fw):
                stats[u]["ud_train_sentences_quoting_unit"] += 1
                continue
            train_keep[u].append(x)
            for w, l in toks:
                train_non[u][w][l] += 1

    # ---- GLAUx: counts with and without each unit ----
    full = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    removed = {u: collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])) for u in a.units}
    lemma_cache = {}
    n_sent = 0
    for doc, sid, analysis, words in glaux_sentences(a.glaux):
        n_sent += 1
        fw = folded_words(w[0] for w in words if not w[3])
        out_of = []
        for u in a.units:
            if any(doc.startswith(p) for p in units[u]["glaux_docs"]):
                out_of.append(u)
                stats[u]["glaux_sentences_of_unit"] += 1
            elif overlaps(u, fw):
                out_of.append(u)
                stats[u]["glaux_sentences_quoting_unit"] += 1
        manual = analysis == "manual"
        for form, lemma, postag, artificial in words:
            if artificial or not form or not postag or postag[0] in SKIP_TAGS or postag[0] not in AGDT_POS:
                continue
            if form.startswith("-") or form.endswith("-") or not lemma:
                continue
            f = normalize_form(form)
            if not any(c.isalpha() for c in f):
                continue
            raw = normalize_lemma(lemma)
            if raw not in lemma_cache:
                r = canon.resolve(raw)
                lemma_cache[raw] = r.lemma if r.action != "drop" else None
            lem = lemma_cache[raw]
            if lem is None:
                if not manual:
                    continue
                lem = raw
            full[f][lem][0 if manual else 1] += 1
            for u in out_of:
                removed[u][f][lem][0 if manual else 1] += 1
    print(f"GLAUx: {n_sent:,} sentences, {len(full):,} forms ({time.time() - t0:.0f}s)", flush=True)

    # ---- shipped table and its lemma convention for GLAUx lemmata ----
    shipped = read_table(find_table(a.tables, "lemma_lookup"))
    conv = collections.defaultdict(collections.Counter)
    full_choice = {}
    for f, lemmas in full.items():
        g = choose(lemmas)
        full_choice[f] = g
        if f in shipped:
            conv[g][shipped[f]] += 1
    convention = {g: c.most_common(1)[0][0] for g, c in conv.items()}

    def glaux_key(k):
        nk = normalize_form(k)
        for x in (nk, lower_first(nk)):
            if x in full:
                return x
        return None

    for u in a.units:
        st = stats[u]
        gold_forms = set()
        for x in gold[u]:
            for r in x.words:
                gold_forms.add(nfc(r[1]))
                gold_forms.add(normalize_form(r[1]))
        table = {}
        for k, v in shipped.items():
            kk = nfc(k)
            from_unit_train = False
            if kk in train_full:
                non = train_non[u].get(kk)
                if non:
                    if majority(train_full[kk]) == majority(non):
                        table[k] = v
                        st["kept_ud"] += 1
                    else:
                        table[k] = majority(non)
                        st["revoted_ud"] += 1
                    continue
                from_unit_train = True
            gk = glaux_key(k)
            if gk is not None:
                rem = removed[u].get(gk, {})
                non = {l: [m - rem.get(l, (0, 0))[0], au - rem.get(l, (0, 0))[1]] for l, (m, au) in full[gk].items()}
                gn = choose(non)
                if gn is None:
                    st["dropped_only_in_unit"] += 1
                    continue
                if from_unit_train:
                    val = convention.get(gn, gn)
                    table[k] = v if val == v or gn == v else val
                    st["unit_train_form_from_glaux"] += 1
                elif gn == full_choice[gk]:
                    table[k] = v
                    st["kept_glaux"] += 1
                else:
                    table[k] = convention.get(gn, gn)
                    st["revoted_glaux"] += 1
                continue
            if from_unit_train:
                st["dropped_only_in_unit"] += 1
                continue
            if kk in gold_forms or normalize_form(k) in gold_forms:
                st["dropped_earlier_table_form_in_unit"] += 1
                continue
            table[k] = v
            st["kept_earlier_table"] += 1
        st["shipped_keys"] = len(shipped)
        st["heldout_keys"] = len(table)
        st["changed_lemma"] = sum(1 for k, v in table.items() if shipped[k] != v)

        d = a.out / u
        tdir = d / "tables"
        if tdir.exists():
            shutil.rmtree(tdir)
        tdir.mkdir(parents=True)
        write_conllu(d / "gold.conllu", gold[u], with_split=True)
        write_conllu(d / "train.conllu", train_keep[u])
        (tdir / "grc_lemma_lookup.json").write_text(dumps(dict(sorted(table.items()))) + "\n", encoding="utf-8")
        shutil.copy(find_table(a.tables, "lemma_exc"), tdir / "grc_lemma_exc.json")
        cmd = [sys.executable, str(tables_tools / "build_propn_rule_tables.py"),
               "--train", str(d / "train.conllu"), "--lexica", str(lexica),
               "--canonical", str(a.grecy_tools / "lemma_lookup"),
               "--lookup", str(tdir / "grc_lemma_lookup.json"), "--out-dir", str(tdir)]
        if attic.exists():
            cmd += ["--redirect", str(attic)]
        subprocess.run(cmd, check=True, env={**os.environ, "GRECY_ROOT": str(ROOT)})
        if u in norm_stats:
            st["gold_lemmas_normalized"] = norm_stats[u]["changed"]
            st["gold_headwords_from_map"] = norm_stats[u].get("headword_from_map", 0)
        st["gold_sentences"] = len(gold[u])
        st["gold_tokens"] = sum(len(x.words) for x in gold[u])
        st["train_sentences"] = len(train_keep[u])
        info = {"unit": u, **units[u], "stats": dict(st)}
        (d / "build.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(u, json.dumps(dict(st), ensure_ascii=False), flush=True)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

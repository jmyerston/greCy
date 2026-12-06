# POS-aware lemma table from GLAUx, hand annotation preferred (Dec 6, 2026)

## Files (this folder)
- `grc_lemma_lookup_pos.json`: full table, for use in greCy. 544,120 forms, 550,438 (form, POS) keys.
- `grc_lemma_lookup_pos_eval.json`: the same build minus every GLAUx sentence that shares a 5-word
  sequence with UD-PROIEL dev or test (4,134 sentences, 87k tokens). Use only this one for evaluation.
- `scripts/`: `extract_glaux.py` (runs on the GLAUx XML), `build_pos_lookup.py`, `align_gold.py`,
  `tag_ud.py`, `eval_lookup.py`, `pipe_eval.py`.

Format: `{"pos": {form: {CLASS: lemma}}, "form": {form: lemma}, "classes": {UPOS: CLASS}, "meta": {...}}`.
Lookup: try `pos[form][class]`, then `form[form]`, each also with the first letter lowercased.

## How it is built
- Source: GLAUx v2.1 (local copy), all 969k sentences. 1.22M tokens from hand-annotated (`manual`)
  sentences, 15.5M from automatic ones.
- Key: normalized form + coarse POS class. Forms: NFC, elision → U+02BC, grave → acute, second
  (enclitic) acute removed. The runtime must apply the same normalization (`normalize_form`).
- POS classes are deliberately coarse so that common tagger confusions do not change the key:
  NOUN (NOUN, PROPN), VERB (VERB, AUX), ADJ, NUM, PRON (PRON, DET, article), ADP,
  ADV (ADV, PART, CCONJ, SCONJ, INTJ). Predicted UPOS is right 96.0% on PROIEL test; the class 97.1%.
- Lemma choice per key: if any hand-annotated sentence has the key, its most frequent manual lemma
  wins; otherwise the most frequent automatic lemma. Manual beat a different automatic majority on 959 keys.
- Lemma filter: greCy-tools `canonical.py` (LSJ > Bailly > LGPN spelling, Logeion keep-only).
  Automatic lemmata it cannot place are dropped (159k tokens); manual lemmata are kept (6.3k tokens).
- Skipped: punctuation, artificial/elliptic "E" tokens, PROIEL split pieces ("-δὲ", "κα-").
- Only 3,676 forms get a different lemma depending on POS (ἄρχων noun/verb, ψηλαφήσεις, τάχεος,
  ὁσίαν, ἦ, ταύτῃ...). Some of these come from single automatic errors (ταύτῃ NOUN → ταύτης).
- No UD training data is merged in: GLAUx already holds the PROIEL and AGDT treebanks, with lemmas
  converted to the LSJ-style convention.

## Evaluation, UD-PROIEL test (13,314 tokens), leak-free table, gold tokenization
Two gold standards: the UD-PROIEL lemma (PROIEL convention), and the GLAUx hand annotation of the same
sentence (LSJ-style target convention; 972 of 1,047 sentences aligned, 12,700 tokens). "Unseen" = form
absent from UD-PROIEL train (1,397 tokens). Raw exact match, no convention mapping, so these are not
comparable with the 99.20 in eval-table-results.md.

Lookup table alone:

| Variant | UD gold | UD unseen | GLAUx gold | GLAUx unseen |
|---|---|---|---|---|
| Old eval table (form only) | 94.91 | 80.89 | 96.56 | 82.31 |
| New, form only | 93.79 | 77.88 | 97.13 | 79.78 |
| New, form + POS, gold POS | 94.03 | 78.24 | 97.27 | 80.15 |
| **New, form + POS, predicted POS** | 93.95 | 78.17 | **97.23** | 80.07 |
| Manual and auto pooled, form + POS, predicted | 93.98 | 78.24 | 97.06 | 80.15 |
| Manual and auto pooled, form only | 93.77 | 77.95 | 96.90 | 79.85 |

Dev gives the same picture (GLAUx gold: old 96.21, new form only 96.99, new form + POS 97.04).

Full pipeline (trf tagger, lookup, then Morpheus and proper-noun steps):

| Lookup used | UD gold | UD unseen | GLAUx gold | GLAUx unseen |
|---|---|---|---|---|
| Old eval table | 96.40 | 91.62 | 97.94 | 93.36 |
| New, form only | 95.61 | 91.20 | **98.47** | 92.91 |
| New, form + POS (predicted) | 95.63 | 91.27 | 98.46 | 92.99 |
| Shipped pipeline (leaky, reference) | 95.82 | 92.34 | 98.39 | 94.63 |

## Findings
1. Against the target (LSJ-style) convention the new table is better: +0.7 alone, +0.5 in the pipeline.
   Against UD-PROIEL's own lemmas it is worse by about 1 point, as expected, because it no longer
   carries PROIEL conventions (ὑμεῖς → σύ, -ως adverbs → adjective, οὕτω(ς) → οὕτως, τὶς → τις).
2. Preferring hand annotation helps a little: +0.17 (form + POS) and +0.23 (form only) on GLAUx gold.
3. POS keying adds only about +0.1 when the table is used alone, and nothing once Morpheus runs after it.
   Tagger errors do not hurt it (predicted POS within 0.04 of gold POS), thanks to the coarse classes.
4. On unseen forms the old table does better (82.3 vs 80.1). Most of that comes from forms the new
   build rightly excludes: the old eval table contained UD-Perseus training, which includes Herodotus
   passages that are also in UD-PROIEL test (e.g. ἠδίκεον, θαρσέομεν). So the old table still leaked a bit.
5. GLAUx gold itself has quirks: relative οἳ/ἥ/ὃ in Herodotus is lemmatized ὁ, ὦν → οὖν.

## Not done
- No greCy component reads the POS table yet (spaCy's lookup lemmatizer is form-only).
- POS-specific entries resting on one automatic token could be pruned to the form-only lemma.

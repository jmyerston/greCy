# greCy documentation

This folder documents how greCy works beyond what the top-level README covers. For now it
covers the lemmatizer.

| File | What it covers |
|---|---|
| [lemmatizer.md](lemmatizer.md) | The lemmatizer component: the order of its steps, its options, input normalization, Morpheus, proper names |
| [lemma-tables.md](lemma-tables.md) | The lookup tables in `data/lookup_normalization`: what each holds, its format, how it is built |
| [lemma-policy.md](lemma-policy.md) | The lemma convention: which dictionary decides a headword, and the general rules (suppletive verbs, adverbs, cross-references, names, contract verbs ...) |
| [lemma-rulings.md](lemma-rulings.md) | Individual decisions about particular words (pins, remaps, part-of-speech splits), with dates |
| [lemma-evaluation.md](lemma-evaluation.md) | The gold standard, how it is converted to the convention, and how lemmatization is tested |

The policy itself is kept as a machine-readable rule file, `lemma_lookup/lemma_rules.yaml`, in
the companion repository greCy-tools, with one test per rule (`lemma_lookup/test_lemma_rules.py`).
These pages describe that file in prose; where the two differ, the rule file is the one that is
applied, and this documentation should be corrected.

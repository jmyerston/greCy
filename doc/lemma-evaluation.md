# Gold standard and evaluation

## The gold standard

greCy's models are trained on UD Ancient Greek PROIEL (greCy is moving to PROIEL only). Its
lemmas are converted to the convention of [lemma-policy.md](lemma-policy.md); the converted
files are in `assets/UD_Ancient_Greek-PROIEL/`. Every token whose lemma was changed keeps the
original in its MISC column (`ProielLemma=...`), so the conversion can be audited or undone.
The conversion is done by the same greCy-tools scripts (`lemma_lookup/grecy_tables/`) that correct the tables
(see [lemma-tables.md](lemma-tables.md)).

## Checking tables and gold against the policy

greCy-tools' `lemma_lookup/validate_lemmas.py` checks every lemma of the lookup table, the
exception table and the gold against the rule file. It writes a report only and never changes
a table. For each lemma it gives a verdict:

| Verdict | Meaning |
|---|---|
| `ok` / `agree` | The lemma is what the rules decide |
| `remap` | The rules decide another lemma (`proposed_lemma`), with the rule that decided it |
| `open` | No rule settles it; the question is written out for a decision |
| `unchecked` | No stored Logeion answer yet |

It runs from the greCy-tools folder, with the local dictionary texts (Eulexis LSJ and Bailly,
which are not distributed with either repository):

    python3 lemma_lookup/validate_lemmas.py --grecy ../greCy --level lemma \
        --lsj-text data/lexica/raw/eulexis/LSJ.1940-8.1.txt \
        --bailly-text data/lexica/raw/eulexis/Bailly2020a.txt

Remaps proposed by the validator are applied only after they have been reviewed.

## Testing the lemmatizer

Lemma accuracy is spaCy's `lemma_acc`: an exact match on every token, with no allowance for
accents and no tokens left out.

* **UD-PROIEL test split.** The standard score. The lookup table contains forms from GLAUx,
  which includes almost all of the UD test sentences, so this score is not free of leakage;
  the shipped tables are complete on purpose (they are not trained, and a research tool should
  know as many forms as possible).
* **Held-out test.** A leak-free score comes from texts that are in neither the tables nor the
  training data: PapyGreek documentary papyri (the default) and optionally UD-PTNK (Septuagint
  Genesis and Ruth). The held-out gold is converted to the convention by the same rule file.
  It is run with `weasel run heldout` on the branch `heldout-lemma-test`.

### Held-out authors (Dec 8, tables of 09dc416)

For each author or book, every lemma resource is rebuilt without it: the UD-PROIEL training
sentences of the author, the GLAUx sentences of the author, and every UD or GLAUx sentence that
shares a 5-word sequence with it (quotations) are removed, and forms attested only there drop
out of the lookup table. The tagger is the released PROIEL trf model (v3.8.2), which trained on
the training split of these texts; "tagger-unseen" scores only their dev/test sentences. Run:

    python -m weasel run heldout . --vars.heldout_units "herodotus nt matthew mark luke john acts revelation paul"

| Held-out unit | tokens | unseen forms % | lookup alone | **held-out** | unseen forms | tagger-unseen | shipped (leaky) |
|---|---|---|---|---|---|---|---|
| Herodotus | 112,439 | 34.5 | 93.49 | **97.38** | 94.44 | 96.57 | 99.49 |
| New Testament | 131,482 | 20.3 | 97.94 | **98.83** | 95.17 | 98.90 | 99.80 |
| Matthew | 20,953 | 8.3 | 98.79 | **99.39** | 96.14 | 99.58 | 99.78 |
| Mark | 12,964 | 7.1 | 98.51 | **99.32** | 93.81 | 99.38 | 99.81 |
| Luke | 22,332 | 9.4 | 98.31 | **99.23** | 94.69 | 99.41 | 99.75 |
| John | 18,089 | 6.5 | 99.24 | **99.68** | 96.77 | 99.66 | 99.89 |
| Acts | 20,640 | 13.1 | 97.66 | **99.01** | 94.21 | 99.11 | 99.77 |
| Revelation | 11,034 | 9.9 | 98.88 | **99.23** | 93.86 | 98.94 | 99.76 |
| Pauline letters and Hebrews | 23,432 | 12.6 | 97.91 | **99.15** | 94.77 | 99.38 | 99.84 |

After the rulings on the held-out disagreements (Dec 8, greCy e30ca67: comparatives under the
positive, Ἴων → Ἴωνες, Ἱερουσαλήμ → Ἱεροσόλυμα, Δαυείδ → Δαυίδ, ἐπείρομαι → ἐπέρομαι, χράομαι →
χράω, gold εἶμι and μακράν fixes): Herodotus **97.45** (unseen 94.70), New Testament **98.82**
(95.16), Matthew 99.36, Mark 99.33, Luke 99.21, John 99.68, Acts 98.98, Revelation 99.23, Paul
99.14; all units per token 98.56. The gold and the tables now agree on these words; the
errors left on them come from forms the held-out tables lack, where the fallback (Morpheus,
name rules) returns a lemma the rule file would have changed (Ἱερουσαλήμ, Δαυείδ, πλέον → πλειών).

With fallback lemmata passed through the rule file (`lemma_redirect`, greCy 16c4b8c; the
held-out units use the shipped redirect table, which holds lemma decisions only, no forms):
Herodotus **97.80** (unseen forms 95.61), New Testament **99.00** (95.91), Matthew 99.39, Mark
99.39, Luke 99.23, John 99.71, Acts 99.02, Revelation 99.23 → 99.26, Paul 99.18; all units per
token 98.74 (unseen 95.64).

With ὁ / ὅς / ἕ told apart by the tagger's features (greCy f70010b): Herodotus **98.17**, New
Testament **99.04**, Matthew 99.42, Mark 99.41, Luke 99.32, John 99.72, Acts 99.04, Revelation
99.33, Paul 99.20; all units per token 98.88 (unseen forms 95.65). DET 99.86 / PRON 97.93 in
Herodotus, 99.97 / 99.67 in the New Testament.

Proper nouns are the weakest class (Herodotus 92.4, New Testament 86.6). Many remaining errors
are disagreements between the converted gold and the tables rather than lemmatizer mistakes
(e.g. Ἴωνες vs Ἴων, Ἱερουσαλήμ vs Ἱεροσόλυμα, Πειλᾶτος vs Πιλᾶτος); see
`metrics/heldout/UNIT.json` for the most frequent errors.

With exact proper-name matching (no accent- or itacism-lenient respelling; the name form is the
token's NORM from spaCy's grc language) and Semitic NT names under their ει headword where the
corpus attests it (Δαυείδ, Πειλᾶτος, Ἠλείας ...; ι spellings are lookup surface forms), greCy
fcd6043: Herodotus **98.16** (PROPN 93.2), New Testament **99.10** (PROPN 92.8), Matthew 99.56,
Mark 99.49, Luke 99.42, John 99.73, Acts 99.10, Revelation 99.37, Paul 99.19; all units per token
98.92 (unseen forms 95.77).

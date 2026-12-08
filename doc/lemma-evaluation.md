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

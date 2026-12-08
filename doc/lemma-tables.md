# Lemma tables

The tables live in `data/lookup_normalization/`, one JSON file per table, named and shaped as in
[spacy-lookups-data](https://github.com/explosion/spacy-lookups-data) (which has no Ancient
Greek tables of its own). `scripts/custom_functions.py` registers them for the language `grc`,
so `spacy.lookups.load_lookups("grc", ["lemma_lookup"])` works and the lemmatizer loads them
when it is initialized. The configs load them with `spacy.LookupsDataLoader.v1`.

The scripts that build and correct the tables are not part of greCy: they live in the companion
repository greCy-tools, in `lemma_lookup/grecy_tables/`, with their input lists and change
records, and write their results into a greCy checkout.

| File | Shape | Size (Dec 2026) | Used for |
|---|---|---|---|
| `grc_lemma_lookup.json` | `{form: lemma}` | 1.2 million forms | Step 2, the lookup |
| `grc_lemma_exc.json` | `{pos: {form: [lemma]}}`, pos = lowercase UPOS | propn 708, noun 40, adj 40, adv 11 | Step 1 (non-names) and the name step |
| `grc_lemma_index.json` | `{"propn": [names]}` | 30,421 names | Known names, for the name rules |
| `grc_lemma_rules.json` | `{rule_set: [[old_suffix, new_suffix], ...]}` | 46 rule sets | Suffix rules for names |
| `grc_lemma_rules_groups.json` | `{"propn": [[rule_set, [Feat=Val, ...]], ...]}` | 46 groups | Which rule sets apply to which case/number/gender |
| `grc_lemma_redirect.json` | `{lemma: lemma}` | 2,180 lemmata | Step 5: fallback lemmata through the rule file (optional table; rebuild with greCy-tools' `build_lemma_redirect.py` after rule-file changes) |
| `grc_lexeme_norm.json` | `{form: norm}` | 3,527 | Token norms (`[initialize.lookups]`) |
| `grc_propn_attic.tsv` | name → Attic name, with source | | Record of the Ionic → Attic name respellings |

## The lookup table

`grc_lemma_lookup.json` maps a form to one lemma, without regard to part of speech. It is meant
to be as complete as possible: greCy is a research aid and the treebanks are small, so the
shipped table includes every form we can lemmatize reliably. It was built
(greCy-tools' `lemma_lookup/grecy_tables/build_lemma_lookup.py`) from, in rising order of precedence:

1. the GLAUx corpus (Keersmaekers), hand-annotated sentences preferred over machine-annotated
   ones, with lemmas respelled to the dictionary convention, plus spelling variants of each key
   (an acute on the last syllable written as grave, elision written with ’, a capitalised first
   letter);
2. forms of the earlier greCy table (treebank training data, LSJ, Bailly, GLAUx) missing from
   1, kept only if their lemma is known to LSJ, Bailly, LGPN or Logeion;
3. the converted UD-PROIEL training data: the most frequent gold lemma of a form wins.

Since then the table has been corrected by greCy-tools' `lemma_lookup/grecy_tables/apply_*.py`,
each of which applies a set of decisions to the lookup table, the exception table and the
converted gold at once, and can be run again without harm:

| Script | What it applies |
|---|---|
| `apply_pronoun_rulings.py` | Plural personal pronouns under ἐγώ / σύ; indefinite τις |
| `apply_dec8_rulings.py` | The per-lemma decisions of 8 December (πρῶτος, πραΰς, χίλιοι ...) |
| `apply_function_word_rulings.py` | Function words following Logeion's parse (ἐπειδή → ἐπεί ...) |
| `apply_supp_compounds.py` | Compound suppletive aorists under the compound present (προεῖδον → προοράω) |
| `apply_place_ethnic_fixes.py` | Ethnics and adjectives that had been filed under place names |
| `apply_validator_remaps.py` | Every lemma the rule file decides differently (`validator_remaps_dec8.tsv`: lemma, new lemma, deciding rule), after all review questions were ruled on 8 Dec 2026 |

On 8 Dec 2026 the 196 forms whose lemma was a lone lowercase letter or a letter with the numeral
overline (β̅ → β, η → η̅, and fragments such as τω → ω, οντες → ο) were removed; they are listed in
greCy-tools' `lemma_lookup/grecy_tables/removed_letter_numeral_forms.tsv`. Single letters themselves are lemmatized
under the capital (see [lemma-policy.md](lemma-policy.md), section 9).

The 287 entries for letter numerals written with the numeral sign ʹ or ͵ (αʹ, ιβʹ, ͵αρʹ, and
variants mapped to them such as Ια → ιαʹ) were removed as well (8 Dec 2026; list in
greCy-tools' `lemma_lookup/grecy_tables/removed_keraia_numerals.tsv`). A numeral now keeps its own form as lemma.
Recognising numerals is left to spaCy's `like_num` (spacy/lang/grc/lex_attrs.py), which covers
bare letter numerals up to 100 but not the numeral sign.

Because a form can have only one lemma here, a form whose lemma depends on the part of speech
(ἀρχήν the noun vs ἀρχήν the adverb) keeps the more common lemma in this table, and the other
reading goes into the exception table.

## The exception table

`grc_lemma_exc.json` is keyed by part of speech, as in spaCy's rule lemmatizers:

* `propn`: irregular names (Διός → Ζεύς) and the convention spelling of a name
  (Πυθαγόρης → Πυθαγόρας). Built by greCy-tools' `build_propn_rule_tables.py`, partly by
  hand, partly learned from the gold training data.
* `noun`, `adj`, `adv`, ...: forms whose lemma depends on the predicted part of speech. These
  are checked before the lookup. At present: the forms of ἱερόν (noun → ἱερόν, adjective →
  ἱερός), substantivized adjectives with a dictionary entry of their own, and the adverbs
  αὐτοῦ, τῇ, ἄλλῃ, ἀκμήν, ἀρχήν, δημοσίᾳ, μήτι, which share their form with a case of a pronoun or noun.

A new decision that depends on part of speech belongs here, not in the lookup table.

## The name tables

`grc_lemma_index.json`, `grc_lemma_rules.json` and `grc_lemma_rules_groups.json` are built by
greCy-tools' `lemma_lookup/grecy_tables/build_propn_rule_tables.py`:

* the suffix rules are learned from the PROPN tokens of the training treebanks, on strings
  without diacritics, grouped by case, number and gender (plus one group for any morphology);
* the index of known names gathers LSJ, Bailly, LGPN, the lemmas of the training treebanks,
  Logeion and the capitalised lemmas of the lookup table, each spelled as the highest authority
  spells it;
* the `propn` exceptions are training forms that the rules get wrong, hand entries (gods,
  indeclinable months) and the Attic spelling of names (`grc_propn_attic.tsv`).

The script keeps the non-name keys of the exception table when it rewrites it.

## Formatting

greCy-tools' `lemma_lookup/grecy_tables/format_tables.py` writes the tables as plain JSON, two-space indented,
one entry per line, so that changes show up as readable diffs. Use its `dumps` when writing a
table from a script.

# The lemmatizer

greCy has a single lemmatizer component, `grecy_lemmatizer`, defined in
`scripts/custom_functions.py`. It is built the way spaCy builds its own language-specific
lemmatizers (Spanish, Modern Greek, Catalan, French): a subclass of `spacy.pipeline.Lemmatizer`, registered for Ancient Greek
(`grc`), running in `rule` mode, and reading standard spaCy lookup tables (see
[lemma-tables.md](lemma-tables.md)). It sits after the tagger and morphologizer, because it
uses the part of speech (UPOS) and morphological features they predict:

    ... morphologizer, tagger, parser, grecy_lemmatizer ...

Its name is its own, so spaCy's standard `lemmatizer` stays available for Ancient Greek and the
two can run in one pipeline, for example spaCy's lookup lemmatizer on the shipped table before
greCy's (set `overwrite = true` on `grecy_lemmatizer` for it to replace the lookup lemmas):

    nlp.add_pipe("lemmatizer", config={"mode": "lookup"})
    nlp.add_pipe("grecy_lemmatizer", config={"overwrite": True})

## Order of the steps

For each token the lemmatizer does the following, in this order.

0. **Input normalization.** A form written with iota adscript, as in papyri and inscriptions
   (ἱερῶι, τῆι, ἀποδῶι), is read with iota subscript (ἱερῷ, τῇ, ἀποδῷ). η or ω followed by a
   bare ι is always converted; α only when it carries the accent (ᾶι → ᾷ), since αι is
   otherwise a diphthong (καί).
1. **Article, relative and dative οἱ** (DET and PRON tokens). The forms of ὁ and ὅς are told
   apart by the tagger's features, following the PROIEL gold: forms in τ- and the unaccented
   ὁ ἡ οἱ αἱ → ὁ (also where Herodotus uses them as relatives); the accented ὅ ἥ οἵ αἵ ἅ → ὅς
   when tagged PronType=Rel, otherwise ὁ (οἳ μὲν … οἳ δέ); οἱ tagged as a dative pronoun → ἕ
   ("to him"); other relative forms (οὗ, ᾧ, ἧς …) → ὅς when tagged PronType=Rel. Final.
1. **Part-of-speech exceptions** (`lemma_exc`, not for proper nouns). If the token's form is
   listed under its predicted part of speech, that lemma is final. This is where words whose
   lemma depends on the part of speech are settled: ἱερόν as a noun → ἱερόν, as an adjective
   → ἱερός; αὐτοῦ as an adverb → αὐτοῦ, otherwise → αὐτός (see
   [lemma-rulings.md](lemma-rulings.md)).
2. **Lookup** (`lemma_lookup`). The lemma listed for the form, or the form itself if it is not
   in the table.
3. **Morpheus** (optional, on by default in the large and transformer models). Morpheus, the
   Perseus morphological analyser, is run through [ikelos](https://github.com/jmyerston/ikelos),
   a pure-Python port. Among its analyses of the form, the lemmatizer picks the one that best
   fits the predicted UPOS and morphology. The lookup lemma breaks ties, and it is kept when
   Morpheus does not know the word. A form seen in the training data whose table lemma
   Morpheus does not offer (a treebank convention, e.g. εἰπεῖν → λέγω) keeps the table lemma.
   Morpheus lemmas are mapped to the treebank's spelling where training data shows a fixed
   correspondence (εἶπον → λέγω), compound lemmas such as `σύν-λέγω` are joined (συλλέγω), and
   lemmas Morpheus writes in Latin letters (it has about 150 English or Latin lemmas, e.g.
   "Flavius") are rejected, so the lookup lemma stands.
4. **Proper names** (capitalised PROPN tokens only). See below.
5. **Redirect** (`lemma_redirect`, optional table). The lemma from steps 2 to 4 is passed
   through the lemma decisions of greCy-tools' rule file, so a lemma that Morpheus or the name
   rules produce for a form missing from the table ends where the tables would have put it
   (νέα → ναῦς, Ἱερουσαλήμ → Ἱεροσόλυμα, Δαυείδ → Δαυίδ, ἀμείνων → ἀγαθός). A grave accent in
   the lemma becomes acute. Lemmata of the lookup table are never redirected, and step 1's
   exceptions are final. The table is built by greCy-tools'
   `lemma_lookup/grecy_tables/build_lemma_redirect.py`.

Mode `lookup` is spaCy's plain lookup lemmatizer on `lemma_lookup` alone.

## Proper names

Names are lemmatized with suffix rules chosen by case, number and gender, as in spaCy's Spanish
lemmatizer (`lemma_rules`, `lemma_rules_groups`), and checked against a list of known names
(`lemma_index`). The differences from spaCy's stock rule lemmatization:

* the form is not lowercased;
* rules work on the form without diacritics; a form whose ending a rule changed is matched
  against the index without diacritics, then written as the index has it, because Greek
  accents move with the ending (Φιλίππου → Φίλιππος, Περικλέους → Περικλῆς);
* **matching is otherwise exact** (8 Dec 2026): a form or lemma whose ending is unchanged
  matches a known name only if it is spelled exactly the same. No name is respelled by
  accent, breathing, diaeresis or itacism alone (Ἰωαθάμ stays Ἰωαθάμ, not Ἰωάθαμ). Variant
  spellings such as ι for the NT's ει (Πιλᾶτος for the headword Πειλᾶτος) are surface forms
  in the lookup table, not a lenient match;
* the form a name is compared in is the token's NORM, as spaCy's grc language gives it
  (grave → acute; the second accent an enclitic throws back dropped: Ὀνήσιλός τις →
  Ὀνήσιλος), with its capital restored; with a spaCy whose grc NORM is only the lowercase
  form, grave → acute alone applies. A rule that changes only the iota subscript of the
  ending (the dative Μαλήνῃ → Μαλήνη) gives a name only if the stem is spelled as in the
  form;
* for a form the lookup table does not have (`known_names`): a form that is itself a known
  name stays as it is when it is indeclinable (no Case, foreign ending: Βενιαμίν) or when
  neither an ending nor Morpheus gives another known name (an Ionic Παυσανίης still goes to
  Παυσανίας); a feminine token goes to a known place in -α/-η rather than to a masculine
  ethnic (Πυθίη → Πυθία, not Πύθιος);
* with `backoff`, shorter suffixes are tried until one gives a known name (Ξέρξου: -ξου →
  Ξέρξος is unknown, -ου → Ξέρξης is known);
* breathings must agree (`breathing = "strict"`): Ἑλιφάς is not turned into Ἐλίφας;
* with `protect_indeclinable`, a token without the feature Case (UD's mark of an indeclinable
  name, e.g. Ἀβραάμ) gets no suffix rules;
* with `foreign_endings`, a name ending in a letter no Greek word ends in (anything but a
  vowel, ν, ρ, ς, ξ, ψ: Θώθ, Ἰακώβ, Δαυίδ) is treated as an indeclinable foreign name and keeps
  its form, unless `lemma_exc` gives another spelling (Ἱερουσαλήμ → Ἱεροσόλυμα);
* a form listed in `lemma_exc["propn"]` gets its listed lemma first (Διός → Ζεύς; Egyptian
  months such as Φαῶφι map to themselves), and the lemma found is looked up once more there,
  which gives the convention spelling of a name (Πυθαγόρης → Πυθαγόρας: names take the Attic
  form, see [lemma-policy.md](lemma-policy.md)).

## Options

Set in the `[components.grecy_lemmatizer]` block of a config file:

| Option | Default | Meaning |
|---|---|---|
| `mode` | `"rule"` | `"rule"`: all steps above; `"lookup"`: lookup table only |
| `morpheus` | `true` | Run the Morpheus step (needs ikelos). The small (`_sm`) models set it to `false` |
| `min_convention_forms` | 3 | Training forms needed before a Morpheus-to-treebank lemma mapping is learned |
| `use_lookup_tiebreak`, `lookup_weight` | `true`, 2.0 | How much the lookup lemma counts when choosing among Morpheus analyses |
| `prior_weight` | 1.0 | Weight of how often a lemma was seen for the form in training |
| `trust_seen_lookup` | `true` | Keep the table lemma for training forms whose lemma Morpheus does not offer |
| `backoff`, `breathing`, `protect_indeclinable`, `foreign_endings`, `known_names` | `true`, `"strict"`, `true`, `true`, `true` | Name step, see above |

What the Morpheus step learns from the training data (how Morpheus's tags correspond to UD,
the lemma conventions, frequencies) is saved with the model (`morpheus/tables.msgpack`).

## Where the lemmas come from

The lemmas the lemmatizer outputs follow one convention, described in
[lemma-policy.md](lemma-policy.md): the headword chosen by the dictionaries (Logeion, LSJ,
Bailly), with a few general rules and individual decisions on top. The tables and the
converted gold standard are both brought into line with that convention; the lemmatizer
itself contains no lemma policy beyond what the tables encode.

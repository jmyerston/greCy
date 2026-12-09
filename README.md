# greCy
## Ancient Greek models for spaCy

greCy is a set of spaCy ancient Greek models and its installer. The models were trained using modified (corrected) versions of the [Perseus](https://universaldependencies.org/treebanks/grc_perseus/index.html) and  [Proiel UD](https://universaldependencies.org/treebanks/grc_proiel/index.html) corpora. 

The PROIEL treebank distributed with greCy includes the punctuation of the original PROIEL release (2018), which the official UD conversion leaves out. Its sentences follow the orthographic convention of the edition. However some PROIEL annotations end in a comma; these are joined with the following one (the later part attached as `parataxis`), so that, as in Perseus, a sentence ends with . · or ;.  PROIEL scores are therefore not directly comparable with the official UD figures.

In general, models trained with the Proiel corpus perform better in POS Tagging and Dependency Parsing, while Perseus models are better at sentence segmentation using punctuation, and Morphological Analysis. Lemmatization is similar across the large and transformer models because they share the same  or similar lemmatizers (see below).

### greCy or an LLM?

For most annotation work, `grc_proiel_trf` is a better choice than a general-purpose LLM. In the comparison below, `grc_proiel_trf` was more accurate than Claude Opus 5.5 on part of speech, morphology and lemmas; it costs nothing per word and runs on your own machine, keeping your research projects private. Its main weakness is dependency parsing, where the LLM was better. If parsing accuracy is an important part of your project an LLM can be worth using.

| Accuracy (%) | `grc_proiel_trf` 3.8.2 | Claude Opus 5.5 |
| ------------ | ---------------------: | --------------: |
| UPOS         |              **98.36** |           97.77 |
| XPOS         |              **98.44** |           97.72 |
| Morphology   |              **94.22** |           92.89 |
| Lemma        |              **98.20** |           97.89 |
| UAS          |                  87.89 |       **91.72** |
| LAS          |                  84.29 |       **86.15** |

### Lemmatization

After having tested spaCy's built-in neural lemmatizer and lookup tables, I have decided to integrate into greCy, Morpheus, the Perseus morphological analyser, through [ikelos](https://github.com/jmyerston/ikelos), a pure-Python port.

greCy has one lemmatizer component, `grecy_lemmatizer`, built like spaCy's own language lemmatizers (Spanish, Modern Greek, Catalan, French): a subclass of spaCy's `Lemmatizer`, registered for Ancient Greek (`grc`), in `rule` mode. For each word it takes, in order:

1. the lemma of the greCy look-up table (`lemma_lookup`);
2. the Morpheus analysis that best fits the part of speech and morphology predicted by the model, with its lemma mapped to the conventions of the treebank the model was trained on (for example εἶπον → λέγω); the look-up lemma breaks ties and is kept for words Morpheus does not know;
3. for proper nouns, suffix rules chosen by case, number and gender, as in spaCy's Spanish lemmatizer (`lemma_rules`, `lemma_rules_groups`), checked against a list of known names (`lemma_index`), with a table of irregular names (`lemma_exc`, e.g. Διός → Ζεύς). Names take their Attic spelling, the Logeion headword (Πυθαγόρης → Πυθαγόρας).

```
... morphologizer, tagger, parser, lemmatizer ...
```

The tables follow the layout of [spacy-lookups-data](https://github.com/explosion/spacy-lookups-data), one file per table in `data/lookup_normalization`: `grc_lemma_lookup.json`, `grc_lemma_index.json`, `grc_lemma_exc.json`, `grc_lemma_rules.json`, `grc_lemma_rules_groups.json`, `grc_lemma_redirect.json` and `grc_lexeme_norm.json`. `scripts/custom_functions.py` registers them for `grc`, so `spacy.lookups.load_lookups("grc", ["lemma_lookup"])` works and the lemmatizer loads them itself when it is initialized. The scripts that build them live in the companion repository greCy-tools. The lemma convention, the tables and the individual lemma decisions are documented in [doc/](doc/README.md).

The small (`_sm`) models do not use Morpheus (`morpheus = false`): they lemmatize with the look-up table and the proper-noun rules only, and do not need ikelos.

ikelos and the Morpheus stem library it bundles are licensed under MPL-2.0.

#### Held-out lemma test

The look-up table is large (1.2 million forms) and partly built from GLAUx, which contains the UD-PROIEL texts, so the lemma score on the UD-PROIEL test set is optimistic. The held-out test measures the lemmatizer on texts that neither the tables nor the training data contain:

```
python -m weasel assets
python -m weasel run heldout        # heldout-build, heldout-tag, heldout-eval
```

The default test set is [PapyGreek](https://github.com/papygreek/papygreek-treebanks) (documentary papyri, 3rd c. BCE – 6th c. CE; CC BY-SA 4.0), fetched as an asset and not stored here. Documentary papyri are absent from GLAUx and from the UD treebanks, so the shipped tables are used as they are. The test uses the editor's regularised layer (`form_reg`, `lemma_reg`); editorial sigla are removed from the forms, and gaps and letter numerals are left out.

- `heldout-build` prepares each unit in `corpus/heldout/UNIT/`: the gold sentences (`gold.conllu`), the lemma tables, and the training split from which the lemmatizer learns its Morpheus tables. The gold lemmata of another treebank follow other conventions (PapyGreek follows Perseus practice), so they are converted to greCy's: homonym digits removed, spelling as in LSJ, Bailly or LGPN, names capitalised and in their Attic spelling, and, if present, the headword decisions of the lemma rule file (greCy-tools `validate_lemmas.py --conllu corpus/heldout/UNIT/gold_raw.conllu --out DIR/validate_UNIT`, passed as `heldout_gold_maps`; for example εἶπον → λέγω). The original lemma is kept as `RawLemma=` and scored too.
- `heldout-tag` tags the gold sentences with `heldout_model` (gold tokenization, its lemmatizers left out).
- `heldout-eval` runs the lemmatizer of `scripts/custom_functions.py` and writes `metrics/heldout/UNIT.json` and `metrics/heldout/summary.md`. The score is spaCy's `lemma_acc` (exact match on every token). Also reported: the look-up table alone, words whose form is not in the training split, and the raw gold.

Other units (`scripts/heldout/units.json`, chosen with `heldout_units`): `ptnk` (UD-PTNK, Septuagint Genesis and Ruth), and `nt`, `herodotus` and single NT books from UD-PROIEL. These texts are in the tables, so for them `heldout-build` rebuilds the tables without them: GLAUx without their documents and without any sentence sharing a five-word sequence with them (quotations), the look-up table without forms attested only there, and the proper-noun and Morpheus tables from the training split without them. This needs the GLAUx dump (`grecy_tools`: a greCy-tools checkout with `data/glaux_bundle/*.tsv.gz` and `data/lexica`). The tagger is not retrained, so for UD-PROIEL texts only the dev and test sentences are unseen by it (reported separately).

The released models always ship the complete tables; the held-out test is the leak-free measurement.


### Installation

The `grecy` installer, which had been deprecated, has been restored. It needs Python 3.10 or later, and the transformer models (`_trf`) currently need Python 3.13 or earlier because of `spacy-transformers`; the other models also work on Python 3.14. First install it from [PyPI](https://pypi.org/project/grecy/):

``` bash
pip install -U grecy
```

Then install any of the following models:

* grc_perseus_sm
* grc_proiel_sm
* grc_perseus_lg
* grc_proiel_lg
* grc_perseus_trf
* grc_proiel_trf
* grc_ner_trf

by replacing MODEL with its name:

``` bash
python -m grecy install MODEL
```

The installer downloads the most recent version of the model from the [Releases page](https://github.com/jmyerston/greCy/releases) and installs it in the Python environment that runs the command.

To remove a model:

``` bash
python -m grecy uninstall MODEL
```

You can also install a specific version of a model directly with pip, using its wheel (`.whl`) file from the Releases page. For example, to install grc_proiel_sm from the [v3.8.2 release](https://github.com/jmyerston/greCy/releases/tag/v3.8.2):

``` bash
pip install https://github.com/jmyerston/greCy/releases/download/v3.8.2/grc_proiel_sm-3.8.2-py3-none-any.whl
```

or, if you already downloaded the file:

``` bash
pip install grc_proiel_sm-3.8.2-py3-none-any.whl
```

The suffixes after the corpus name, _sm, _lg, and _trf, indicate the size of the model which directly depends on the word embedding used for training. The smallest models end in _sm (small) and are the less accurate ones: they are good for testing and building lightweight apps. The _lg and _trf are the large and transformers models which are more accurate. The _lg were trained using fasttext word vectors in the spaCy floret version, and the _trf models were trained using a special version of BERT, pertained by ourselves with the largest available Ancient Greek corpus, namely, the TLG.  The vectors for large models were also trained with the TLG corpus.


### Loading

As usual, you can load any of the seven models with the following Python lines:

```
import spacy
nlp = spacy.load("grc_proiel_XX")
```
Remember to replace  _XX  with the size of the model you would like to use, this means, _sm for small, _lg for large, and _trf for transformer. The _trf model is the most accurate but also the slowest.

### Use

spaCy is a powerful NLP library with many application. The most basic of its function is the morpho-syntantic annotation of texts for further processing. A common routine is to load a model, create a doc object, and process a text:

```
import spacy
nlp = spacy.load("grc_proiel_sm")

text = "καὶ πρὶν μὲν ἐν κακοῖσι κειμένην ὅμως ἐλπίς μʼ ἀεὶ προσῆγε σωθέντος τέκνου ἀλκήν τινʼ εὑρεῖν κἀπικούρησιν δόμον"

doc = nlp(text)

for token in doc:
    print(f'{token.text}, lemma: {token.lemma_} pos:{token.pos_}')
    
```

#### The apostrophe issue

Unfortunaly, there is no consensus among the different internet projects that offer ancient Greek texts about how to represent the Ancient Greek apostrophe. Modern Greek simply uses the regular apostrophe, but ancient texts available in Perseus and Perseus under Philologic use various unicode characters for the apostrophe. Instead of the apostrophe, we find the Greek koronis, modifier letter apostrophe, and right single quotation mark. Provisionally, I have opted to use modifier letter apostrophe in the corpus  with which I trained the models. This means, that if you want the greCy models to properly handle the apostrophe you have to make sure that the Ancient Greek texts that you are processing use the modifier letter apostrophe **ʼ** (U+02BC ). Otherwise the models will fail to lemmatize and tag some words in your texts that ends with an 'apostrophe'.

### License

The code, models and data have different licenses: see [LICENSE](LICENSE). The PROIEL and Perseus models can't be used commercially, because their treebanks don't allow it.

### Building

I offer here the project file, I use to train the models in case you want to customize your models for your specific needs. The six standard spaCy models (small, large, and transformer) are built and packaged using the following commands:


1. python -m weasel assets
2. python -m weasel run all








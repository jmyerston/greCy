# Lemma policy

This page states the convention that greCy's lemmas follow: which headword a word is filed
under, and how it is spelled. The convention applies to everything greCy ships: the lookup
and exception tables, and the gold standard the models are trained and tested on (UD-PROIEL,
converted to it; see [lemma-evaluation.md](lemma-evaluation.md)).

The policy is applied by a rule engine in the companion repository greCy-tools
(`lemma_lookup/lemma_rules.py`), which reads every rule from one file,
`lemma_lookup/lemma_rules.yaml`. Each rule there has an identifier (given below in brackets,
e.g. `adv.nominal`), the decision it records with its date, and a test. A case that no rule
settles is reported as an open question; it is never guessed.

## 1. The principle: the dictionaries decide

The headword, and its spelling, are chosen by the dictionaries, in this order:

1. **Logeion's parse** of the word ("Parsed as a form of: ..."), as stored from Logeion's own
   answer (`prec.logeion_parse`);
2. **LSJ** (`prec.lsj`);
3. **Bailly** (`prec.bailly`);
4. for names only, **Pleiades** (places) and then **LGPN** (persons), which may confirm that a
   name exists but never respell it (`names.pleiades`, `names.lgpn`);
5. **Pape**, only to confirm that a word exists before a lemma would otherwise be dropped; Pape
   never respells a word or chooses its headword (`prec.pape`).

Two things never decide a headword:

* the practice of other annotated corpora (GLAUx, the Perseus treebank, PROIEL's original
  lemmas). They were useful for coverage, but where their lemma differs from the dictionaries,
  the dictionaries win;
* Morpheus. It was measured as a possible main guide and rejected, because its headwords break
  the dictionaries' spelling (θνήσκω without iota subscript, lost diaeresis, Ionic stems,
  lowercase and Latin-letter names). It is used by the lemmatizer to choose among readings,
  not to set the convention.

Only Logeion answers stored from Logeion itself are used. Lookups done by hand in a browser
are not evidence. Where the person responsible for the convention has read a parse on Logeion
themselves, it is recorded in the rule file (`person_parses`: ἔσοδος → εἴσοδος, ἐπειδάν → ἐπεί,
ἰδού → ὁράω, ταμεῖον stays).

**Logeion's parse needs a dictionary link (trial, Dec 8).** At the level of the lemma, Logeion's
parse is accepted only if the word's own LSJ or Bailly entry names the word it is parsed under;
a difference of accent alone does not count as a link. This keeps Logeion from moving a word
with an entry of its own under an unrelated one (κλάω "break" under κλαίω, ἔργω "shut in"
under ἔργον). Parses recorded in `person_parses` are exempt.

## 2. Spelling of lemmas

Every lemma, and every input form before lookup, is normalized:

* Unicode NFC; Bailly's curly beta ϐ → β;
* elision marks (’ ' ᾽ ᾿) → ʼ (U+02BC, greCy's apostrophe);
* homonym numbers dropped (ἐρύω2 → ἐρύω);
* grave → acute; a second accent thrown back by an enclitic is dropped (ἄνθρωπός → ἄνθρωπος);
* iota adscript → iota subscript (ἱερῶι → ἱερῷ).

## 3. Verbs

* **Suppletive verbs go under the present** (`supp.present`): εἶπον, ἐρῶ → λέγω; ἦλθον →
  ἔρχομαι; εἶδον, ὄψομαι → ὁράω; ἤνεγκα, ἤνεγκον, οἴσω → φέρω; εἷλον → αἱρέω; ἔφην → φημί;
  ἔσχον → ἔχω; ἔφαγον → ἐσθίω; ἔπιον → πίνω.
* **Their compounds go under the compound present** (`supp.compounds`): προεῖδον → προοράω,
  ἀποίσω → ἀποφέρω, but only if the compound present is an LSJ or Bailly headword and an entry
  links the two. Otherwise the compound keeps its own lemma or is left open. παρεῖπον and
  ὑπεῖπον keep their own lemma.
* **εἶμι** "go" is its own lemma, not ἔρχομαι, as in Logeion. **δεῖ** is its own lemma, not
  δέω.
* **Contract verbs take the uncontracted headword** (`contract.uncontracted`): ζάω, not ζῶ,
  even where LSJ files the entry under the contracted form, provided a dictionary links the two
  spellings. Applies to verbs only (δῶ "house" is not a verb).
* σέβω goes under σέβομαι, LSJ's headword (Bailly has σέβω).

## 4. Adverbs

Adverbs keep the part of speech ADV in the treebank whatever their lemma. Their lemma depends
on how they are formed.

**a. Adverbs in -ως formed from an adjective go under the adjective** (`adv.ws`), following
Logeion's parse: καλῶς → καλός, ὁμοίως → ὅμοιος, πάντως → πᾶς, ἁπλῶς → ἁπλόος. Where Logeion
parses the adverb as its own headword, it keeps it (οὕτως).

**b. Adverbs in -ως formed from a participle keep their own lemma** (`adv.ws_participle`, and
the individual decision for ὄντως): ὄντως, λελογισμένως, ἱκνουμένως. Logeion is inconsistent
here (ὄντως is its own headword, other participial adverbs are parsed under the verb), so these
follow PROIEL's practice. This is a deliberate exception to "Logeion first".

**c. Other adverbs formed from a noun, adjective or pronoun keep their own lemma**
(`adv.nominal`, decided 8 Dec 2026). This covers adverbs formed by a local or temporal suffix,
or fixed case forms used as adverbs:

| Formation | Examples (lemma = the adverb itself) | Not filed under |
|---|---|---|
| -θεν "from" | μακρόθεν, πάντοθεν, κυκλόθεν, οὐρανόθεν, ἀρχῆθεν, πατρόθεν, μητρόθεν, παιδιόθεν | μακρός, πᾶς, κύκλος ... |
| -θι "at" | αὐτόθι, ἄλλοθι, ἑτέρωθι | αὐτός, ἄλλος, ἕτερος |
| -τε "when" | πάντοτε, ἄλλοτε | πᾶς, ἄλλος |
| dative in -ῃ | πάντῃ, ἄλλῃ, τῇ | πᾶς, ἄλλος, ὁ |
| genitive | αὐτοῦ "here, there" | αὐτός |
| accusative | ἀρχήν "at all", ἀκμήν "still" | ἀρχή, ἀκμή |
| other | μεγαλωστί, σάφα, ἐπίπαν, οὔτι, μήτι, δημοσίᾳ | μέγας, σαφής, πᾶς, οὔτις, μήτις, δημόσιος |

The rule applies when the word is tagged ADV, is a headword in LSJ or Bailly, and Logeion parses
it under a noun, adjective or pronoun. It does not apply to:

* -ως adverbs (rules a and b);
* spelling variants that differ only in accent or form (νυν → νῦν, νυνί → νῦν);
* adverbs whose parse is itself an adverb, particle or conjunction (ἐχθές → χθές, ἐξαπίνης →
  ἐξαίφνης, τοιγαροῦν → τοιγάρ).

Several of these adverbs share their written form with a case of the word they come from
(αὐτοῦ is also the genitive of αὐτός; ἀρχήν is also the accusative of ἀρχή; τῇ is also the
dative of the article; δημοσίᾳ is also the dative of δημόσιος). For these the part of speech decides: the lookup table keeps the
nominal reading, and an exception for ADV gives the adverb (see
[lemma-tables.md](lemma-tables.md)).

The reason for c, in contrast to a: a -ως adverb can be formed from almost any adjective and
is a regular part of its paradigm, as dictionaries treat it; these adverbs are formed by
suffixes with their own meaning ("from", "at", "when"), have their own entries in LSJ and
Bailly, and are not part of the noun's or pronoun's inflection.

## 5. Pronouns and function words

* The plural personal pronouns go under the singular, as in Morpheus: ἡμεῖς, ἡμῖν → ἐγώ;
  ὑμεῖς, ὑμῖν → σύ.
* The indefinite pronoun is τις, the interrogative τίς; the accent of the form decides.
* **Function words that the dictionaries file under another word follow Logeion's parse**
  (`xref.function_logeion`): ἐπειδή → ἐπεί, διόπερ → διό. Adverbs such as μήτι and δημοσίᾳ
  are not covered here but by the adverb rule (section 4c): they keep their own lemma.
  Where Logeion parses the word as itself, it keeps its own lemma: μάλιστα, μᾶλλον, μέντοι.
* Exceptions: the reflexive ἕ keeps its own lemma (Logeion parses it as οὗ "where", which
  would merge two different words); καθάπερ → καθά, following LSJ (no stored Logeion answer).

## 6. Nouns and adjectives

* **Substantivized adjectives with an entry of their own are split by part of speech**
  (`pos.hieron`, `pos.substantivized`): ἱερόν as a noun → ἱερόν, as an adjective → ἱερός;
  likewise πλατεῖα / πλατύς, πρωΐα / πρώϊος.
* **Comparatives and superlatives go under their positive** (`degree.positive`, 8 Dec 2026),
  as the PROIEL gold files them, even where LSJ gives them a full entry: ἀμείνων, ἄριστος,
  βελτίων → ἀγαθός; πλείων, πλεῖστος → πολύς; κρείσσων, κράτιστος → κρατύς; ἐλάσσων,
  ἐλάχιστος → ἐλαχύς; χείρων → κακός; adverbial ones too (προσωτέρω → πρόσω, ἄγχιστα → ἄγχι).
  The positive is the one LSJ names ("Comp. of X", "irreg. Sup. of X"). They keep their own
  lemma when LSJ derives them as adjectives of their own ("Comp. Adj. from ἄνω": ἀνώτερος;
  πρότερος), names two positives (μείων "of ὀλίγος or μικρός"), or has no positive in use
  (ὕστερος, ὕψιστος); ἥσσων stays, as in the gold; μᾶλλον and μάλιστα keep their own lemma
  (function words).
* **Diminutives listed as headwords keep their own lemma** (`xref.diminutive`): δελτίον, not
  δέλτος.

## 7. Cross-references in the dictionaries

Many dictionary entries only point elsewhere ("v. X", "= X", "c. X"). Whether to follow the
pointer depends on what kind of pointer it is.

* **Followed** (`xref.follow`): a bare stub leading from a non-standard form to the standard
  one, LSJ first, then Bailly: a dialect or epic stub (Σμύρνη → Σμύρνα; Doric ᾱ → Attic η), a
  spelling variant, a contracted verb, an ι → ει spelling (`xref.spelling_ei`: σύμμικτος →
  σύμμεικτος, Ποτίδαια → Ποτείδαια, νίφω → νείφω).
* **Never followed** (`xref.never`): from a standard form to an epic or Ionic one (δώδεκα, not
  δυώδεκα; δένδρον, not δένδρεον; Attic pure α is not replaced by Ionic η).
* **Not followed when the preverb differs** (`xref.prefix`): καταθεματίζω stays, although LSJ
  gives "= ἀναθεματίζω".
* **LSJ "Y = X" is substituted** (`xref.equals`), synonyms included (ζηλεύω → ζηλόω), unless
  Bailly has an entry of its own for Y (πειθός stays, though LSJ says "= πιθανός"). "= sq." and
  "= prec." are left open. Bailly's "c. X" ("comme X") is never substituted.
* **An entry with its own grammar and a cited passage is a headword** even if it also points
  elsewhere (`xref.own_entry`): Ἠδωνοί, Βρίγες, ἀνάλημψις stay.
* Pointers the classifier cannot place are listed for a decision (`xref.other`, pending).

## 8. Proper names

* **Names take the Attic form, the Logeion headword** (`names.attic`): Πυθαγόρης → Πυθαγόρας,
  Ἡρακλέης → Ἡρακλῆς. The Ionic form stays only where Logeion has no Attic headword.
* **Doric names follow the dictionary headword**: Δάμων → Δήμων, Ἑρμᾶς → Ἑρμῆς, Κομάτας →
  Κομήτης.
* **Names in -λεως keep the Attic declension** (`names.attic_declension`): Θρασύλεως,
  Περίλεως, Τυνδάρεως, not -λαος.
* **Ethnonyms follow the dictionary headword as written, plural included**
  (`names.ethnonym_dictionary`): Βρίγες, Λοκροί, since the singular is often unattested.
  A plural name whose dictionary entry is a pointer to the singular entry that lists it as its
  plural goes under the singular (`xref.names_plural`: Γέται → Γέτης).
  Where LSJ has a plural ethnic entry, the singular goes under it too (8 Dec 2026: Ἴων →
  Ἴωνες, Παίων → Παίονες; Σαδδουκαῖος → Σαδδουκαῖοι).
* **NT names with no dictionary entry follow the gold** (8 Dec 2026): Δαυείδ (ει, see below), Ἠσαΐας, Ἰσκαριώθ;
  Ἱερουσαλήμ and Μαριάμ are merged into Ἱεροσόλυμα and Μαρία.
* **Semitic NT names keep the ει of the text in the headword, consistently, wherever the ει
  spelling is attested in the corpus** (8 Dec 2026; greCy is for classical Greek, so the
  PROIEL text's spelling wins over Nestle-Aland's ι): Δαυείδ, Πειλᾶτος, Ἠλείας, Ἰερειχώ,
  Λευεί, Βενιαμείν, Ἐλιακείμ ... (27 names, `ind.nt_names_ei.*`, `ind.daueid`). The ι spellings
  (Δαυίδ, Πιλᾶτος, Βενιαμίν) are surface forms of the ει headword in the lookup table. There is
  no spelling-lenient matching (ει = ι) anywhere in the lemmatizer.
  The rule covers proper names only: the -ίτης nouns (Ἰσραηλίτης, Λευίτης, Νινευίτης,
  Ἱεροσολυμίτης) and Χερουβίμ keep their current lemma; Λευεί and Λευείς stay two lemmas, as in
  the gold; Ἠλείας keeps the gold's smooth breathing (8 Dec 2026). With this ruling the tables
  are considered done.
* **Names are matched exactly**: a name is never respelled by accent, breathing or diaeresis
  alone; only an ending changed by declension may move the accent (see
  [lemmatizer.md](lemmatizer.md)).
* **A name follows a cross-reference only to another name** (`xref.names`): Σκαιαί stays,
  although Bailly points to σκαιός.
* **Places**: a place known to Pleiades keeps its name even where Bailly points to the
  ethnic adjective (`xref.names_place`: Βισαλτία stays).

## 9. Letters

A single letter, in either case, is lemmatized under the capital, as LSJ and Bailly head their
letter entries ("Α, α, ἄλφα, τό, indecl."; "Ξ, ξ, ξεῖ"): ξ and Ξ → Ξ, ω → Ω (`letters.capital`,
8 Dec 2026). The names of the letters (ἄλφα, βῆτα, ξεῖ) are words with their own entries and
keep their own lemmas. Numerals written with a letter (αʹ, α̅) are not covered by this rule.

## 10. Individual decisions

Words decided one by one, without a general rule, are listed in
[lemma-rulings.md](lemma-rulings.md).

# Individual lemma decisions

These are decisions about particular words, made where no general rule of
[lemma-policy.md](lemma-policy.md) gives the right answer, or where the dictionaries and
Logeion disagree. Each is a rule in greCy-tools' `lemma_lookup/lemma_rules.yaml` (identifier in
the last column) and is applied to the tables and the gold standard.

* **Own lemma** ("pin"): the word is its own headword, even where Logeion or a cross-reference
  would file it under another word.
* **Remap** ("map"): the word is always filed under another headword.
* **Split by part of speech**: the lemma depends on the tag; in greCy this is an entry of the
  exception table (`lemma_exc`), checked before the lookup.

## Own lemma

| Word | Instead of | Reason | Date | Rule |
|---|---|---|---|---|
| δεῖ | δέω | own entry in LSJ, DGE, Bailly, Pape | 7 Dec 2026 | `ind.dei` |
| εἶμι | ἔρχομαι | own headword in Logeion; its compounds too | 6 Dec 2026 | `ind.eimi` |
| ὄντως | εἰμί | adverb from a participle | 7 Dec 2026 | `ind.ontos` |
| τις | τίς | indefinite vs interrogative; the accent decides | 7 Dec 2026 | `ind.tis` |
| δώδεκα | δυώδεκα | standard form, never the epic one | 7 Dec 2026 | `ind.dodeka` |
| ἕ | οὗ | reflexive pronoun, not the adverb "where" | 8 Dec 2026 | `ind.he` |
| παρεῖπον | παραλέγω, παράφημι | aorist with no present in use | 8 Dec 2026 | `ind.pareipon` |
| ὑπεῖπον | ὑπαγορεύω, ὑπολέγω | aorist with no present in use | 8 Dec 2026 | `ind.hypeipon` |
| κλάω | κλαίω | κλάω "break" stays; κλάω "weep" goes under κλαίω, told apart by form (κλαυ-) or sense, never wholesale | 8 Dec 2026 | `ind.klao` |
| ἔργω | ἔργον | the verb "shut in" (= εἴργω), not the noun | 8 Dec 2026 | `ind.ergo` |
| θνῄσκω | ἀποθνῄσκω | two different headwords | 8 Dec 2026 | `ind.thnesko` |
| δούλη | δοῦλος | own entry in Bailly | 8 Dec 2026 | `ind.doule` |
| συβαρίζω | συβριάζω | "live like a Sybarite", Bailly's headword | 8 Dec 2026 | `ind.sybarizo` |
| σίκα | σίκη | Laconian "pig" (LSJ, Hsch.), not σῖκα = σίκη "dagger" (LSJ: dat. pl. σίκαις); σῖκα, σίκαις, σίκῃσι go under σίκη | 8 Dec 2026 | `ind.sika` |
| μήτι | μήτις | adverb rule (the rule alone misses it: LSJ's μήτις entry reads as an adverb entry) | 8 Dec 2026 | `ind.meti` |
| πιπράσκω | πέρνημι | | 8 Dec 2026 | `ind.pipraskō` |
| ἐπιλανθάνω | ἐπιλήθω | | 8 Dec 2026 | `ind.epilanthanō` |
| δεκατέσσαρες | δέκα | | 8 Dec 2026 | `ind.dekatessares` |
| πραΰς | πρᾶος | | 8 Dec 2026 | `ind.praus` |
| ἐπενδύω | ἐπενδύνω | | 8 Dec 2026 | `ind.ependyō` |
| Φθιώτης | Φθία | | 8 Dec 2026 | `ind.phthiōtēs` |
| μεσότοιχον | | | 8 Dec 2026 | `ind.mesotoichon` |
| μητρολῴας | μητραλοίας | | 8 Dec 2026 | `ind.mētrolōias` |
| πατρολῴας | πατραλοίας | | 8 Dec 2026 | `ind.patrolōias` |
| πρεσβῦτις | πρεσβύτης | | 8 Dec 2026 | `ind.presbytis` |
| προσκέπτομαι | προσκοπέω | | 8 Dec 2026 | `ind.proskeptomai` |
| Ἀρεοπαγίτης | | | 8 Dec 2026 | `ind.areopagitēs` |
| πρῶτος | πρότερος | | 8 Dec 2026 | `ind.prōtos` |
| Δαυίδ, Ἠσαΐας, Ἰσκαριώθ | | NT names with no dictionary entry keep the gold's lemma | 8 Dec 2026 | `ind.dauid`, `ind.esaias`, `ind.iskarioth` |

## Remaps

| Word | Filed under | Reason | Date | Rule |
|---|---|---|---|---|
| ἡμεῖς (ἡμῖν, ἡμᾶς ...) | ἐγώ | personal pronouns follow Morpheus | 7 Dec 2026 | `ind.hemeis` |
| ὑμεῖς (ὑμῖν, ὑμᾶς ...) | σύ | personal pronouns follow Morpheus | 7 Dec 2026 | `ind.hymeis` |
| καθάπερ | καθά | LSJ (καθάπερ, v. καθά); no stored Logeion answer | 8 Dec 2026 | `ind.kathaper` |
| χίλιος | χίλιοι | | 8 Dec 2026 | `ind.chilios` |
| ὄνειρον | ὄνειρος | | 8 Dec 2026 | `ind.oneiron` |
| πλεόνως | πολύς | first πλείων; πλείων itself goes under πολύς by the comparative rule (`degree.positive`) | 8 Dec 2026 | `ind.pleonōs` |
| Ἴων (ethnic) | Ἴωνες | the LSJ ethnic entry is plural | 8 Dec 2026 | `ind.iones` |
| Παίων | Παίονες | the LSJ ethnic entry is plural | 8 Dec 2026 | `ind.paiones` |
| Ἱερουσαλήμ | Ἱεροσόλυμα | one city, one lemma, as the gold has it | 8 Dec 2026 | `ind.hierousalem` |
| Μαριάμ | Μαρία | one name, as the gold has it | 8 Dec 2026 | `ind.mariam` |
| Δαυίδ | Δαυείδ | NT name with no dictionary entry; ει headword as attested (first ruled Δαυίδ, as the gold) | 8 Dec 2026 | `ind.daueid` |
| Ἡσαΐας | Ἠσαΐας | NT name with no dictionary entry: the gold's spelling | 8 Dec 2026 | `ind.hesaias` |
| Ἰσκαριώτης | Ἰσκαριώθ | NT name with no dictionary entry: the gold's lemma | 8 Dec 2026 | `ind.iskariotes` |
| ἐπείρομαι | ἐπέρομαι | Ionic verb under the Attic one | 8 Dec 2026 | `ind.epeiromai` |
| Σαδδουκαῖος | Σαδδουκαῖοι | LSJ has only the plural (ethnonyms as the dictionary writes them) | 8 Dec 2026 | `ind.saddoukaios` |
| Δαυίδ, Πιλᾶτος, Ἠλίας, Ἰεριχώ, Νεφθαλίμ, Ἰάϊρος, Ὀζίας, Ἰωσίας, Ἀχίμ, Χοραζίν, Γεθσημανί, Κίς, Λευί, Ἐλιακίμ, Βενιαμίν, Ἀντίπας | Δαυείδ, Πειλᾶτος, Ἠλείας, Ἰερειχώ, Νεφθαλείμ, Ἰάειρος, Ὀζείας, Ἰωσείας, Ἀχείμ, Χοραζείν, Γεθσημανεί, Κείς, Λευεί, Ἐλιακείμ, Βενιαμείν, Ἀντείπας | Semitic NT names keep the text's ει in the headword wherever it is attested in the corpus (also Μελχεί, Ἡλεί, Ἐσλεί, Σεμεείν, Νηρεί, Ἀδδεί, Ἰωρείμ, Ἀδμείν, Ἀρνεί, Σαλείμ, Λευείς, which the gold already had); the ι spellings are lookup surface forms. Replaces the same day's Nestle-Aland ι choice | 8 Dec 2026 | `ind.nt_names_ei.*`, `ind.daueid` |
| χράομαι | χράω | LSJ and Bailly have only a bare pointer to χράω (bare stubs are followed); stated here because LSJ's headword list counts χράομαι as a full entry | 8 Dec 2026 | `ind.chraomai` |
| ἰδού | ὁράω | imperative of ὁράω | 8 Dec 2026 | `prec.logeion_parse` (person_parses) |
| ἐπειδάν | ἐπεί | Logeion's parse | 8 Dec 2026 | `prec.logeion_parse` (person_parses) |
| ἔσοδος | εἴσοδος | Logeion's parse | 7 Dec 2026 | `prec.logeion_parse` (person_parses) |
| σέβω | σέβομαι | Logeion's parse and LSJ's headword (Bailly has σέβω) | 8 Dec 2026 | `prec.logeion_parse` |
| βίβλος | βύβλος | Logeion's parse; LSJ's headword | 8 Dec 2026 | `prec.logeion_parse` |

Superseded on 8 Dec 2026 by the adverb rule (`adv.nominal`): πάντοτε (first recorded under πᾶς,
Logeion's parse), μήτι (was → μήτις) and δημοσίᾳ (was → δημόσιος) keep their own lemma.

## Split by part of speech

| Word | Lemma by tag | Date | Rule | greCy exception table |
|---|---|---|---|---|
| ἱερόν | NOUN → ἱερόν; ADJ → ἱερός | 7 Dec 2026 | `pos.hieron` | `noun`, `adj` (40 forms each) |
| πλατεῖα, πρωΐα ... | NOUN → own lemma; ADJ → the adjective (πλατύς, πρώϊος) | 7 Dec 2026 | `pos.substantivized` | `noun`, `adj` |
| αὐτοῦ | ADV → αὐτοῦ; PRON, DET, ADJ → αὐτός | 8 Dec 2026 | `pos.autou` | `adv` |
| μέλαν | NOUN ("ink", LSJ's own entry) → μέλαν; ADJ → μέλας | 8 Dec 2026 | `pos.melan` | `noun` |
| βράχος (βραχέα ...) | NOUN ("shallows", Bailly's neuter noun) → βράχος; ADJ → βραχύς; never βάτραχος | 8 Dec 2026 | `pos.brachos` | `noun` |
| τῇ, ἄλλῃ, ἀκμήν, ἀρχήν, δημοσίᾳ, μήτι | ADV → the adverb; otherwise ὁ, ἄλλος, ἀκμή, ἀρχή, δημόσιος, μήτις | 8 Dec 2026 | `adv.nominal` | `adv` |

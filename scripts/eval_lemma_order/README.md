# Compare lemmatizer orders on the UD test sets

    python scripts/eval_lemma_order/dump.py grc_proiel_trf assets/UD_Ancient_Greek-PROIEL/grc_proiel-ud-test.conllu proiel.pkl
    python scripts/eval_lemma_order/evalvar.py grc_proiel_trf proiel.pkl assets/UD_Ancient_Greek-PROIEL/grc_proiel-ud-train.conllu

`dump.py` runs an installed model once (gold tokenization) and keeps the predicted UPOS and
morphology, the lookup lemma and the final lemma. `evalvar.py` replays the Morpheus lemmatizer of
`scripts/custom_functions.py` with the model's learned tables under several orders, with the
shipped lookup table and with a leak-free one built from the training set only, and reports
lemma accuracy overall, on forms seen and unseen in training, and how often the lookup fallback fires.

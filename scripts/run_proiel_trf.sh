#!/usr/bin/env bash
# Train and evaluate grc_proiel_trf with the new proper-noun rule lemmatizer and the converted
# (Logeion-style) UD-PROIEL lemmas, with the complete lookup and name tables shipped in the branch.
# The test score is optimistic: the tables come from GLAUx, which contains the PROIEL texts.
# For leak-free numbers use the held-out-author test.
# Usage: scripts/run_proiel_trf.sh GRECY_DIR
# W&B: logs training metrics to project "greCy"; model_log_interval = null and log_dataset_dir = null
# in configs/transformer.cfg, so no checkpoints or data are uploaded.
set -euo pipefail
G=$(cd "$1" && pwd)
cd "$G"
if nvidia-smi >/dev/null 2>&1; then GPU=0; else GPU=-1; echo "no GPU found: training on CPU (slow)"; fi
RUN="proiel-trf-propn-rule-$(date +%Y%m%d-%H%M)"
mkdir -p corpus/parser/proiel/train corpus/parser/proiel/dev corpus/parser/proiel/test training/transformer/proiel-propn metrics
for s in train dev test; do
  python -m spacy convert assets/UD_Ancient_Greek-PROIEL/grc_proiel-ud-$s.conllu corpus/parser/proiel/$s \
    --converter conllu --n-sents 10 --merge-subtokens
done
python -m spacy train configs/transformer.cfg --output training/transformer/proiel-propn --gpu-id $GPU \
  --paths.train corpus/parser/proiel/train/grc_proiel-ud-train.spacy \
  --paths.dev corpus/parser/proiel/dev/grc_proiel-ud-dev.spacy \
  --nlp.lang=grc --code scripts/custom_functions.py \
  --training.logger.run_name "$RUN"
python -m spacy evaluate training/transformer/proiel-propn/model-best \
  corpus/parser/proiel/test/grc_proiel-ud-test.spacy --output metrics/transformer-proiel-propn.json \
  --code scripts/custom_functions.py --gpu-id $GPU
# add the test scores to the W&B run (summary only, no files)
python - "$RUN" metrics/transformer-proiel-propn.json <<'PY'
import json, sys, wandb
api = wandb.Api()
runs = [r for r in api.runs(f"{api.default_entity}/greCy") if r.name == sys.argv[1]]
if runs:
    m = json.load(open(sys.argv[2]))
    for k, v in m.items():
        if isinstance(v, (int, float)):
            runs[0].summary[f"test/{k}"] = v
    runs[0].summary.update()
    print("test scores added to W&B run", sys.argv[1])
else:
    print("W&B run not found; test scores are in", sys.argv[2])
PY
echo "done: metrics/transformer-proiel-propn.json"

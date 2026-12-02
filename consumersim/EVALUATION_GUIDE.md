# Evaluation guide — data-driven ConsumerSim versions

The research task is to predict a consumer's **stated response** to a hypothetical 25% favorite-drink price increase using the rest of their survey answers.

## 1. Select a snapshot

The application contains no dataset at installation. Import a CSV/XLSX file, then find its specific `version_id` via `python -m scripts.list_versions`. Use the same `data/versions/<VERSION_ID>/processed/` files for every compared model. Never evaluate predictions from one version against IDs from another without an explicit alignment audit.

## 2. Maintain a strict holdout

- `agent_profiles.jsonl` contains model-facing inputs, never the 25% outcome answer.
- `evaluation_labels_PRIVATE.csv` contains the original target answer and a **provisional** machine-coded class.
- `src/personas.py` generates narratives from the profile only, with evidence traces.
- All predictions must be generated *before* joining with the held-out answers.
- If any model was trained on these target answers, do **not** report performance on those same respondents as independent test accuracy.

## 3. Review ground truth

Some responses cannot unambiguously be assigned `keep`, `switch`, `buy_less`, or `stop`. Researchers should inspect ambiguous answers, document the rubric, ideally use two independent annotators, and set `review_status=verified` with `reviewed_label=<class>` for clear cases. Others may remain excluded. Save reviewed labels separately; don't overwrite the immutable version snapshot. Verified-label evaluation should use an explicit reviewed CSV with matching agent IDs.

## 4. Metrics

`eligible`: count of labels appropriate for scoring.

`responded`: number of eligible rows receiving one of the comparable outcomes.

`coverage`: responded / eligible.

`selective_accuracy`: correct / responded (undefined if none answered).

`accuracy_all_eligible`: correct / eligible (abstentions and missing count as incorrect).

`macro_F1_all_eligible`: unweighted F1, with abstention impacting the score.

Per-class precision/recall and confusion-matrix analysis should be assessed alongside these summary metrics. Do not rank models based on a tiny unrepresentative labeled subset.

## 5. Reproduce

```bash
python -m pytest -q
python -m scripts.run_scenario \
  --dataset data/versions/<VERSION_ID>/processed \
  --event price_increase --percent 25
python -m scripts.run_team_model \
  --module team_models.example_predictor:predict \
  --dataset data/versions/<VERSION_ID>/processed
python -m scripts.benchmark_team \
  --predictions /secure/predictions.csv \
  --labels /secure/reviewed_labels.csv \
  --out data/runs/model_review
```

Do not use `--exploratory` for official results: it deliberately scores unverified automatically assigned labels for debugging only.

**Important:** The investor scenario dashboard is a hypothetical, rule-based stress-test; it is **not** a validated financial forecast or a live model benchmarking dashboard.

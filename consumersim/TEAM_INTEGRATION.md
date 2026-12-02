# ConsumerSim v5 — Teammate model integration (research only)

The public application has **one five-step investor page** and does not expose an unvalidated model leaderboard. Model comparisons are supported through CLI scripts. **No trained teammate model is shipped or activated by default.**

## Step 1 — Select one saved version

Import the survey with the startup upload screen or CLI:

```bash
python -m scripts.process_forms /path/to/form.csv
python -m scripts.list_versions
```

Choose the version ID. For the examples below, replace `<VERSION_ID>` with the actual folder name, and use:

```text
data/versions/<VERSION_ID>/processed/
  agent_profiles.jsonl
  evaluation_labels_PRIVATE.csv
```

These file paths are generated **only after you import your own data**. No respondent dataset is bundled. Never match teammates' predictions by CSV row order; join using exactly matching `agent_id` values.

## Step 2 — Import teammate predictions

Each teammate should export a CSV or JSONL with columns `agent_id,choice,reason`, using comparable classes such as `keep`, `switch`, `buy_less`, `stop`, or `uncertain`.

```csv
agent_id,choice,reason
c_example_001,keep,within price threshold
c_example_002,switch,selected alternative
```

The IDs above are **placeholders only** and will not match an actual dataset. Real IDs must come from the saved version's `agent_profiles.jsonl`.

```bash
python -m scripts.benchmark_team \
  --predictions /secure/teammate_a.csv /secure/teammate_b.csv \
  --labels data/versions/<VERSION_ID>/processed/evaluation_labels_PRIVATE.csv \
  --out data/runs/team_comparison
```

Results on non-verified provisional labels require `--exploratory` and **cannot be called validated accuracy**. The output includes accuracy across all eligible labels, selective accuracy among answered rows, coverage, and per-class errors. Before reporting research accuracy, manually review the held-out answers and provide a separate verified-label CSV.

## Step 3 — Run reviewed teammate Python code

Place a trusted teammate predictor in `team_models/teammate.py`:

```python
def predict(profile: dict, scenario: dict) -> dict:
    # Replace with your teammate's real model inference.
    # The profile excludes held-out price increase answers.
    return {"choice": "uncertain", "reason": "not configured"}
```

Then run:

```bash
python -m scripts.run_team_model \
  --module team_models.teammate:predict \
  --dataset data/versions/<VERSION_ID>/processed \
  --out data/runs
```

The bundled example predictor, if used, is a hand-written rule for testing the adapter—not a fine-tuned model. Do not execute untrusted code, load unknown serialized model weights, or send identifiable respondent data to external model providers without authorization.

## Why low accuracy may occur

- Real survey answers may be conditional or ambiguous, producing uncertain provisional labels.
- `buy_less`, `switch`, `keep`, and `stop` may not match a teammate's binary label taxonomy.
- The form asks what participants *say* they would do, not actual future purchases.
- Small and unbalanced datasets can produce unstable metrics.
- Train/test leakage through shared respondents, target-answer text, or tuned prompts can inflate scores.
- A model that abstains on most examples can report misleadingly high selective accuracy. Always report coverage.

Collect teammates' code, declared training split, label mapping, prediction CSVs, evaluation protocol and checkpoints for an apples-to-apples comparison. The investor dashboard remains a transparent rule-based sensitivity tool until separately validated model performance justifies a change.

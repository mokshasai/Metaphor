# Metaphor

Unified consumer intelligence platform linking two independent workspaces:

- **ConsumerSim** (`consumersim/`, port `8502`) — **Business Perspective**: For consumer brand founders and operators to test pricing, product ideas, and market shifts using survey-grounded personas.
- **Reaction Lab** (`reaction-lab/`, port `8775`) — **Investor Perspective**: Research terminal benchmarking consumer-informed revenue forecasts against Wall Street consensus.
- **Metaphor Portal** (`metaphor-portal/`, port `8700`) — Umbrella landing page linking both products.

## Run Everything Locally

```bash
python3 run_metaphor.py
```

This starts:
- Metaphor Portal at `http://127.0.0.1:8700`
- ConsumerSim at `http://127.0.0.1:8502`
- Reaction Lab at `http://127.0.0.1:8775`

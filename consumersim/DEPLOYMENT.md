# ConsumerSim deployment

Live product: https://consumersim.vercel.app

The main route serves **AI Consumer Studio**: response data → generated personas → full-panel scenario simulation. `/concepts` retains the older small concept-interview workspace.

## Production configuration

- Vercel team: `anmo` / `anmo2`.
- Project: `consumersim` (`prj_SnTCKPouTWdqrnHpiiKmD4tgY5rI`).
- Entrypoint: `api/index.py`.
- The user explicitly authorized the existing Google API key for ConsumerSim. It is configured as an encrypted **production-only** environment variable. No key is in the source bundle or browser assets.
- The production model is `gemini-3.5-flash-lite`, selected from the model names returned by the provider and verified through actual persona generation and simulation.

The initial configured model failed live. A model-availability diagnostic and supported-model fallback were added. Provider quota errors are distinguished from ordinary failures. The client now paces AI requests and retries temporary rate limits with a visible countdown; exhausted daily quota is not automatically retried.

## Hosted storage and uploads

Response files are parsed in memory without saving them to server disk. Users select preference fields and give permission before sharing them with Google. The generic parser accepts CSV, XLSX and JSON; the old shared versioned-upload routes remain blocked on the hosted demo.

Common identifier columns and email/phone patterns are excluded, but this is not guaranteed anonymization. Users must review free text and have permission to process their data.

Generated populations and completed scenario runs stay in the visitor's browser and can be exported. The current page retains successful partial batches for retries. Refreshing an unfinished run loses its in-memory progress. Complete populations can be reopened and reused without paying to regenerate them.

## What was actually verified

A live Gemini population of 100 personas was generated from 36 explicitly fictional starter rows. All 100 were simulated, the AI summary completed, and the result export and uncertainty filter worked. This was software validation with fictional input, not a real customer study or evidence of demand.

The initial burst of requests hit a provider rate limit; retrying the remaining batches completed the run without inventing the missing decisions. Pacing and automatic temporary-limit retries were then added.

See `PROFESSOR_REVIEW.md` for additional live tests, current limitations and the rubric review. Automated tests use mocked model outputs and are not substitutes for provider checks.

## Local run

```bash
python3 -m pip install -r requirements.txt
python3 run_web.py
```

Use the ignored local `.env` for `GOOGLE_API_KEY` and an optional `GOOGLE_MODEL`. Local default serving is http://127.0.0.1:8502.

## Source and limits

Deployments were made from an explicit reviewed runtime-source allowlist. No survey data, `.env`, test fixtures, unrelated projects, or credentials were included. No new Git commit or Git push was performed.

This is a class-demo application with browser-local storage and best-effort per-instance request throttling, not a production multi-tenant research system or a distributed spending quota.

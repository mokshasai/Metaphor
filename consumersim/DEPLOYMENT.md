# Deployment note — not production ready

The website is fully functional **locally** using FastAPI. The backend intentionally binds to `127.0.0.1` by default. The provided Dockerfile exposes 8502 for controlled development environments **only**.

**Do not expose this build publicly and accept real customer data.** It has no auth, user roles, tenant isolation, or retention controls. For a public pilot, add these features first, then use TLS, encrypted private persistent storage, rate limiting, and secrets management. A static-only hosting service (Netlify/GitHub Pages) can show the marketing section but **cannot** run the upload/simulation backend without a separate API deployment.

For a private internal demo:

```bash
python -m pip install -r requirements.txt
python run_web.py
```

For a shared team demo, use only authorized **non-sensitive** dataset exports and a secured hosting arrangement after adding access controls.

## Vercel

The repository includes a Vercel Python entry point. Set `GOOGLE_API_KEY` in the Vercel project environment and set `CONSUMERSIM_DATA_DIR=/tmp/consumersim` because Vercel's filesystem is ephemeral. Dataset uploads and feedback are demo-only and may disappear between serverless invocations.

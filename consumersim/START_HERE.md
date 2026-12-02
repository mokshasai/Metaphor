# Start ConsumerSim

Live product: https://consumersim.vercel.app

1. Use the fictional example survey or upload an authorized response file.
2. Describe the audience and choose 30–200 AI personas.
3. Review selected fields, confirm permission, and generate the panel.
4. Inspect source facts, AI assumptions, and unknowns.
5. Run a scenario across the full generated panel.
6. Inspect individual choices and export the result. Reuse the saved population for another scenario.

The Google key has been authorized and configured for production. Provider calls still need to complete successfully; a configured key alone is not proof of a successful run. Unavailable AI is never replaced with invented personas or consumer choices.

Local run, from this directory:

```bash
python3 -m pip install -r requirements.txt
python3 run_web.py
```

Keep the terminal open and visit http://127.0.0.1:8502. Read `DEMO_SCRIPT.md` for the presentation flow.

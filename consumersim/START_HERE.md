# Start ConsumerSim Web Studio

1. Install Python 3.11+.
2. In this folder, open a terminal and run:

   ```bash
   python -m pip install -r requirements.txt
   python run_web.py
   ```

3. Open **http://127.0.0.1:8502**.
4. Click **Start a simulation**.
5. Choose **Import a dataset** (your authorized CSV/XLSX or synthetic-agent JSON), or open a **Saved dataset**.
6. Set a scenario, click **Run simulation**, review the results, and download your brief.

**No survey data comes with the download.** Every import creates a fresh folder inside `data/versions/` and retains earlier versions. This is a local-first prototype; do not expose the server publicly with personal data.

Detailed documentation: `README.md`.

# ConsumerSim | Customer Decision Studio

**Try a business decision before the launch.** A modern, independent web prototype inspired by the clear simulation-led customer journey of [Simile](https://www.simile.com/), but built for our own business model: **small consumer brands use their own customer data to explore pricing decisions, marketing ideas, and market disruptions.**

> ConsumerSim is not affiliated with Simile. The website design, name, content, source code and visual elements here are original. We did not copy Simile's proprietary code, branding, dataset, training methods, models, accuracy claims, or customers.

## 1. Start in two commands

Python **3.11+** recommended.

```bash
python -m pip install -r requirements.txt
python run_web.py
```

Open **http://127.0.0.1:8502** in your browser. This is a real, locally served web application, not a static UI mockup. The homepage's introductory example is explicitly illustrative. **All actual results come from data you upload at run time.**

On Mac/Linux you can also run `sh run_mac_linux.sh`, and on Windows double-click `run_windows.bat`.

Run the automated tests (`python -m pip install -r requirements-dev.txt` first if pytest is not installed):

```bash
python -m pytest -q tests
```

**No survey file, synthetic population or business dataset is included with this project.** On the first run, the app asks you to import one or reopen an existing local version.

## 2. What the product does

A beverage founder or campus retailer may wonder: *If we increase our price by 18% while other brands raise theirs by 12%, will our target customers still buy?* Instead of treating a general chatbot response as a forecast, ConsumerSim offers a structured, reproducible scenario test:

1. **Customer data.** Upload a Google Forms CSV/XLSX export or teammate-produced synthetic-agent JSON. Clean source features and store the upload as a new immutable version. Reopen an older version whenever you want.
2. **Personas.** Construct descriptive, evidence-grounded consumer profiles. Where information is missing, we do not invent demographics or behaviors.
3. **Market scenario.** Select a target brand, target/competitor price changes, discretionary-budget squeeze, production-cost pressure, and simulated horizon.
4. **Modeled reactions.** Examine rule-based keep / switch / buy less / stop / uncertain decisions, coverage, monthly quantity sensitivity and individual explanations.
5. **Business insight.** Explore hypothetical revenue and contribution-margin sensitivity, review questions for real-world validation and download a markdown decision brief.
6. **Optional generative AI.** With explicit consent and your own provider key, ask 1–3 personas about a new product concept. This produces possible concerns and validation questions, **not real customer feedback or empirical predictions**.
7. **Pilot feedback.** Testers can rate clarity and usefulness and submit a short product comment. Feedback is stored locally.

## 3. What's new in the web redesign

| Public site | Real workspace |
| --- | --- |
| Original modern landing page | Dataset upload / saved-version selection |
| Clear pricing/product/competition use cases | Evidence-grounded persona previews |
| Explainable three-step workflow | Editable stress-test controls |
| Transparent validation commitments | Monthly charts, panel comparisons and financial sensitivity |
| Responsive desktop/mobile interface | Markdown decision report, optional generative-AI concept interview |

This web frontend **replaces the cluttered 10-page Streamlit navigation**. The default interface is one landing page and one three-step workspace, with the advanced AI concept test and feedback form underneath.

### Screenshots

- `preview/homepage.png` — desktop marketing page
- `preview/mobile-top.png` — responsive mobile layout
- `preview/workspace_no_data.png` — initial data workflow

## 4. Importing datasets

### Standard Google Forms responses (CSV/XLSX)

Use the energy drink survey's **exact 16-column schema**. The parser validates column headings/order, extracts structured data, sets quality flags for ambiguous answers and **holds the +25% price-shock response out of prediction inputs**.

From the homepage, click **Start a simulation** → **Customer data** → choose a CSV/XLSX → **Save new version & open**.

### Synthetic agents JSON (optional)

The alternative importer supports the structure of the team's `energy_drink_agents_1000.json` file, with `metadata` and `agents` containing entries explicitly flagged as synthetic.

- The 1,000 generated agents derived from **79 underlying survey templates** are still only 79 independent sources of human evidence.
- Bootstrapped replicas are not treated as independent proof of market behavior.
- The `price_up_25pct_action` answer is stored separately in `source_labels_RESTRICTED.csv`; it is **never included in persona/model input**.
- Imputed frequencies are withheld from the volume model by default.
- Prices without an explicit `USD` currency designation (including `DOLLAR_UNSPECIFIED`, `UNKNOWN`, `INR`) **are not silently treated as U.S. dollars**; simulated pricing coverage can therefore be very low for this dataset. This is intentional and must be disclosed.

### Immutable local versions

Each successful import creates a unique directory under:

```text
data/
  versions/
    vYYYYMMDDTHHMMSSZ_<random>/
      source.csv | source.xlsx | source.json
      manifest.json
      processed/
        agent_profiles.jsonl
        personas.jsonl
        cleaned_features.csv           # Forms, where available
        evaluation_labels_PRIVATE.csv  # Forms, held out
        source_labels_RESTRICTED.csv   # Synthetic JSON, held out
        qa_summary.json                # Forms, where available
  runs/
    YYYYMMDDTHHMMSSZ_<random>.json
  feedback/
    YYYYMMDDTHHMMSSZ_<random>.json
```

Every upload creates **a new version**, even if the exact same file was previously imported. Incomplete/invalid imports are rolled back. Existing datasets are never overwritten. The user chooses an active dataset in each fresh browser session (there is no hardcoded default). Version directories are ignored by Git and excluded from Docker images.

Use `CONSUMERSIM_DATA_DIR` to change the persistent storage directory:

```bash
CONSUMERSIM_DATA_DIR=/private/consumersim-data python run_web.py
```

## 5. Interpreting scenario controls

| Input | Meaning |
| --- | --- |
| Target brand | Which explicitly mentioned brand's core buyers are evaluated |
| Target price % | Hypothetical change to their per-serving price |
| Competitor price % | Assumed rival price change used for cautious substitution logic |
| Budget squeeze % | Assumed decrease in price tolerance that grows through the selected horizon |
| Input-cost % | Variable unit-cost stress in the financial what-if, not an automatic consumer price change |
| Months | Number of monthly *rule recalculations* (1–12); not autonomous learning |
| Reference price | Fallback for profiles without a known comparable typical price |
| Buy-less retention | Assumed fraction of baseline units purchased when the rule selects `buy_less` |
| Category share | Assumed percentage of overall drinks attributable to the selected brand |
| Company monthly units | Hypothetical corporate volume, in millions |
| Revenue and cost per unit | Hypothetical financial inputs in user-consistent currency units |

The core scoring rules are in `src/investor_workflow.py`. They are **transparent heuristics**, not an empirically calibrated price elasticity model. An empty/uncertain response or an unverified brand match does not become a confident prediction. Non-core panels are shown for comparison but not granted invented conversions to the target brand.

Financial sensitivity uses:

```text
Scenario units = assumed baseline company units x modeled covered-core volume ratio
Scenario unit revenue = baseline unit revenue x (1 + target price %)
Scenario variable unit cost = baseline variable cost x (1 + input cost %)
Revenue = units x revenue per unit
Contribution = units x (revenue per unit - variable cost per unit)
```

**These are conditional calculations, not financial forecasts, net profit estimates, validated market shares, or investment advice.** Coverage metrics reveal how much data contributed.

## 6. Optional generative AI concept interview

ConsumerSim is a *hybrid* MVP: its main price-shock calculation is deterministic; a separate and truly generative feature allows exploratory product-concept interviews.

1. Load a dataset and scroll to **Ask your personas about a new idea**.
2. Write a concept in 4–500 characters.
3. Provide a Google API key or set the local `GOOGLE_API_KEY` environment variable.
4. Choose to sample 1–3 profiles (currently the first profiles in the selected version) and **explicitly confirm consent** before sending permitted profile fields.
5. Read the possible reaction, concern, and validation question for each persona.

`src/ai_concept.py` strictly allows only these fields: `agent_id`, `budget`, `drinks_per_week`, `sugar_preference`, `brands`, `motivation`, `activities`, `unavailable_alternative`. Held-out price-response answers, raw timestamps and unrelated survey text are not sent. The key is never written to `data/` or included in reports. The API uses Gemini JSON schema output and defaults to `gemini-2.5-flash` (availability, costs and provider terms may change).

**Never represent AI personas' hypothetical responses as observed customer interviews.** Existing customer data should only be sent after checking collection consent, access permissions, and the AI provider's data practices.

## 7. Technical architecture

```text
web/index.html               Original marketing site + live customer workspace
web/styles.css               Responsive visual system (no CSS framework)
web/app.js                   Frontend state, file upload, charts and interactions
server.py                    FastAPI endpoints + privacy boundary
run_web.py                   Local server entrypoint
src/dataset_versions.py      Versioned storage and Google Forms import
src/synthetic_import.py      Separate, leakage-aware JSON synthetic-agent import
src/pipeline.py              Survey validation and cleaning
src/personas.py              Evidence-grounded persona descriptions
src/investor_workflow.py     Consumer grouping, stress tests and financial sensitivity
src/ai_concept.py            Optional generative-AI product interview
src/pilot_feedback.py        Local tester-feedback collection
src/benchmarks.py            Reusable advanced teammate-model evaluation utility
tests/                       Backend and web API regression tests
data/                        Empty in distribution; created at run time
```

The API is self-documented at **http://127.0.0.1:8502/api/docs** for local development.

| Endpoint | What it does |
| --- | --- |
| `GET /api/versions` | Lists saved data versions |
| `POST /api/versions` | Uploads and versions a source file |
| `GET /api/versions/{id}` | Loads safe descriptive dataset summary |
| `POST /api/run` | Calculates and saves a hypothetical market stress test |
| `GET /api/runs/{id}/brief` | Downloads the run's markdown brief |
| `POST /api/ai` | Opt-in external AI concept interview |
| `POST /api/feedback` | Saves genuine tester feedback |

## 8. Realistic Track 1 classroom demo (5 minutes)

1. **0:00–0:45:** Explain the small brand's problem: pricing decisions made without enough direct customer research.
2. **0:45–1:30:** Show the clean homepage and its three-step user story.
3. **1:30–2:15:** Import an authorized Forms CSV/XLSX or reopen an already-imported version. Point out the saved version and personas.
4. **2:15–3:25:** Test a scenario: Monster +18%, competitors +12%, budget squeeze 15%, six months.
5. **3:25–4:15:** Explain volume sensitivity alongside **coverage** and show business what-if sensitivity.
6. **4:15–4:45:** Download the decision brief. Optionally demonstrate AI concept feedback if a valid key is available; otherwise explain it and leave it disabled.
7. **4:45–5:00:** Explain the next step: validate uncertain findings through real user interviews and actual sales/price experiments.

## 9. Testing status

The existing research/backend tests and the new web API test suite cover imports, version immutability, label isolation, scenario execution, reports, basic feedback, and permission checks. The user interface has also been exercised in a headless renderer with a **synthetic mock API**; this is a UI integration check, not a deployment or model-accuracy benchmark.

**Not established:** external provider AI performance, live deployed authentication, production-grade multi-tenant isolation, verified price prediction accuracy, paying business users, or actual purchase outcomes.

## 10. Deployment and privacy — IMPORTANT

**Designed for a single-user LOCAL demo.** Its API has **no login, authorization, tenant separation, CSRF protection or rate limiting**. Do not upload sensitive real customer information to a publicly exposed copy. Do not deploy it on a public domain and accept private survey uploads in the current state. The default server binds to `127.0.0.1` on port `8502`.

For public product testing, either use anonymous synthetic data with proper consent or add auth + roles + user-level data isolation + encryption + retention/deletion controls + TLS + rate limiting + secure key management. Store `CONSUMERSIM_DATA_DIR` on a persistent private disk. Static-only hosting such as Netlify cannot run the Python API as-is; deploy the API to a compatible application host.

## 11. Business model & customer promise

**Audience:** early-stage consumer brands, beverage startups, campus retailers and small product teams that need a quick pre-launch research workflow.

**Value:** compare assumptions and identify customer questions in minutes, not claim to replace professional research.

**Potential revenue:** freemium individual studies and paid monthly subscriptions for saved workspaces, larger panels, integrations and collaboration. These are hypotheses; no pricing willingness-to-pay or revenue has yet been proven.

**Distinct from generic ChatGPT:** source-data import/versioning, reusable profiles, explicit assumptions, consistent scenarios, coverage calculations, comparable outputs, and downloadable audit briefs. Product differentiation still needs to be validated with real users.

---

**Independent student prototype.** No survey data is bundled. All example outcomes are illustrative until a user explicitly imports a dataset and runs a scenario. Simile is a reference for category positioning and customer workflow only.

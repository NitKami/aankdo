# Aankdo · AI data analyst for small businesses

> *Aankdo* (आंकड़ो) means "figures". The name comes from the trader's ledger.

India has millions of kirana shops, distributors, clinics, gyms and coaching centres that still run their business from paper registers and simple Excel sheets. They have the data but no time or tools to read it. Aankdo lets an owner **upload a sales sheet, or a photo of their khata, and ask questions in Hindi, English or Hinglish**, like *"Sabse zyada udhaar kiska baaki hai?"*. They get back a short answer, a chart, and the exact calculation behind it.

**Live demo:** https://aankdo.com → click **Try the demo shop**. No sign-up needed.

![Landing page](docs/screenshots/landing.png)

## What it does

| Feature | What the owner gets | How it works |
|---|---|---|
| **Ask Aankdo** (AI analyst) | Plain-language answers with charts, in the language they asked in | Gemini writes pandas code from the table schema → code is safety-checked and run on the real data → Gemini explains the result |
| **Dashboard** | Sales trend, top items, busiest weekdays, payment mix, udhaar to collect, items about to run out, money stuck in dead stock | Pure pandas, no AI needed. Works on messy real-world sheets |
| **Ledger scan** | Photo of a handwritten bill or khata page → editable rows → saved into sales | Gemini vision with a strict JSON schema, Hindi/English handwriting, and a check that the page total matches the rows read |
| **Demo shop** | "Sharma Kirana Store" with 6 months of realistic data (Diwali rush, slow payers, low stock) | Seeded generator in `backend/app/sample_data.py` |
| **Accounts** | Each business sees only its own data | JWT auth, PBKDF2 password hashing, per-user storage |

### Screenshots (live app, real Gemini answers)

**Dashboard:** KPIs, AI-written weekly suggestions, trends, udhaar and stock alerts
![Dashboard](docs/screenshots/dashboard.jpg)

**Ask Aankdo:** the answer, an auto-picked chart, and the exact pandas code that produced the numbers
![Chat](docs/screenshots/chat.jpg)

**Ledger scan:** a photo of a bill becomes editable rows. Dates are read the Indian way, udhaar is detected, and the page total is cross-checked. Try it with `samples/sample_khata_bill.jpg`.
![Ledger scan](docs/screenshots/ledger-scan.jpg)

## Architecture

```mermaid
flowchart LR
    U[Owner's browser<br/>React + Recharts] -->|REST /api| API[FastAPI on Cloud Run]
    API --> DS[(Datasets<br/>CSV + SQLite)]
    API --> INS[Insights engine<br/>pandas]
    API --> AG[Analyst agent]
    AG -->|1. schema + question| G[Gemini<br/>Vertex AI]
    G -->|2. pandas code| AG
    AG -->|3. AST check + run| SB[Sandbox]
    SB -->|4. result| AG
    AG -->|5. explain in user's language| G
    API --> LED[Ledger digitizer] -->|image| G
```

### Design decisions worth talking about

- **Grounded answers, not guesses.** The model never sees the full dataset. It sees the schema and five sample rows, then writes code. Every number in an answer comes from code that actually ran on the owner's data, and the UI shows that code under "How I worked it out".
- **Code sandbox.** AI-written code is parsed with Python's `ast` module before it runs. Imports, dunder access, file and network I/O (`to_csv`, `read_*`, `open`), `eval`/`exec` and dynamic attribute access are blocked. The code only sees copies of the user's dataframes. If the code fails, the agent retries once and passes the error back to the model. See `backend/app/sandbox.py` and its tests.
- **Messy data is the default.** Column names like *Particulars*, *Rakam*, *Party Name* or *Bill Date* are mapped to roles (item, amount, customer, date). Values like `₹1,200` are cleaned up. If only quantity × rate is given, the amount is derived. Try `samples/messy_shop_export.csv`.
- **Built for the actual users.** Indian number formatting (₹1.2L), udhaar (credit) tracking, Hinglish questions and answers, and a mobile layout that works for photographing ledgers.
- **One container.** FastAPI serves both the API and the built React app, so deployment is a single Cloud Run service that scales to zero when idle and costs nothing.

## Tech stack

**Backend:** Python 3.12, FastAPI, pandas, SQLAlchemy (SQLite), PyJWT, Google Gen AI SDK (Gemini via AI Studio or Vertex AI)
**Frontend:** React 19, Vite, React Router, Recharts, hand-written CSS
**Cloud:** Docker, Google Cloud Run, Cloud Build, Vertex AI
**Quality:** pytest (sandbox security, insights, API flows with a mocked LLM), GitHub Actions CI

## Run it on your computer (Windows)

You need **Python 3.11+** and **Node.js 20+** ([nodejs.org](https://nodejs.org), LTS version).

1. Get a free Gemini API key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
2. Double-click **`run-backend.bat`**. The first run sets up everything and creates `backend/.env`. Stop it (Ctrl+C), open `backend/.env`, paste your key after `GEMINI_API_KEY=`, and run it again.
3. Double-click **`run-frontend.bat`** and open **http://localhost:5173**.

Mac/Linux equivalent:
```bash
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
cp .env.example .env   # add your GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
# in another terminal
cd frontend && npm install && npm run dev
```

Without a key, the dashboard still works and the AI pages explain how to switch AI on.

Run the tests: `cd backend && pytest -q`

## Deploy to Google Cloud Run

1. Create a Google Cloud project (the free trial includes $300 of credit) and note its **Project ID**.
2. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), then run `gcloud auth login`.
3. From this folder in PowerShell:
   ```powershell
   .\deploy.ps1 -ProjectId your-project-id
   ```
   Before the first deploy, store your Gemini key in Secret Manager (never in code or env files):
   `gcloud services enable secretmanager.googleapis.com` then
   `printf %s "YOUR_KEY" | gcloud secrets create gemini-api-key --data-file=-`

   The script enables the required APIs, lets Cloud Run read the key from Secret Manager, builds the Docker image with Cloud Build, and deploys to Singapore (`asia-southeast1`, which supports custom domains). It prints the live URL at the end.

   *Why an API key and not Vertex AI?* Free-trial billing accounts get only a small Gemini quota on Vertex AI. The key comes from a separate project with no billing attached, so it stays on Gemini's free tier. `llm.py` supports both, so switching later just means setting `GOOGLE_GENAI_USE_VERTEXAI=true`.

**Cost:** the service scales to zero when unused, and `--max-instances 1` caps spending. Light demo traffic fits comfortably in Cloud Run's free tier and the trial credit.

## Project structure

```
aankdo/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app, serves the React build
│   │   ├── agent.py         # plan → run → explain analyst agent
│   │   ├── sandbox.py       # AST-checked execution of AI-written pandas code
│   │   ├── insights.py      # dashboard metrics (udhaar, reorder, dead stock…)
│   │   ├── ledger.py        # photo → structured rows
│   │   ├── datastore.py     # upload parsing, column-role detection, cleaning
│   │   ├── sample_data.py   # Sharma Kirana Store demo data
│   │   ├── llm.py           # Gemini wrapper (AI Studio or Vertex AI)
│   │   ├── security.py      # password hashing + JWT
│   │   └── routers/         # auth, datasets, ai endpoints
│   └── tests/
├── frontend/src/            # React pages: Landing, Dashboard, Chat, Scan, Data
├── samples/                 # files to try uploading
├── Dockerfile               # one image: React build + FastAPI
└── deploy.ps1               # one-command Cloud Run deploy
```

## Known limitations and roadmap

- **Storage is per instance.** SQLite and CSVs live inside the container, so data resets when Cloud Run restarts. That's fine for a demo. Production would move to **Cloud SQL (Postgres)** for accounts and **Cloud Storage** for files.
- **Free-tier AI can be busy.** Gemini's free tier sometimes returns "high demand" errors. `llm.py` retries and falls back across models (`AANKDO_MODEL` is a comma-separated list) so most questions still get answered.
- **Sandbox has no time limit.** The AST checks block dangerous code, but a slow query could still run long. Next step: run analysis in a separate worker process with a timeout.
- **Roadmap:** WhatsApp interface, automated udhaar reminders, demand forecasting for reorders, Tally/Vyapar import, and multi-branch businesses.

---
Built by Nishnat Dangoria · [github.com/NitKami](https://github.com/NitKami)

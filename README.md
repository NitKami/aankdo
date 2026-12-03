# Aankdo · AI data analyst for small businesses

> *Aankdo* (आंकड़ो) means "figures". The name comes from the trader's ledger.

India has millions of kirana shops, distributors, clinics, gyms and coaching centres that still run their business from paper registers and simple Excel sheets. They have the data but no time or tools to read it. Aankdo lets an owner **upload a sales sheet, or a photo of their khata, and ask questions in Hindi, English or Hinglish**, like *"Sabse zyada udhaar kiska baaki hai?"*. They get back a short answer, a chart, and the exact calculation behind it.

**Live demo:** https://aankdo.com → pick a demo business (kirana, medical store, gym, clinic, coaching centre or salon). No sign-up needed. Or create a free account and upload your own sheet.

![Landing page](docs/screenshots/landing.png)

**Pick a demo business:** six ready-made businesses, each with six months of realistic records
![Demo businesses](docs/screenshots/demos.jpg)

## What it does

| Feature | What the owner gets | How it works |
|---|---|---|
| **Ask Aankdo** (AI analyst) | Plain-language answers with charts, in the language they asked in | Gemini writes pandas code from the table schema → code is safety-checked and run on the real data → Gemini explains the result |
| **Dashboard** | Sales trend, top items, busiest weekdays, payment mix, udhaar to collect, items about to run out, money stuck in dead stock | Pure pandas, no AI needed. Works on messy real-world sheets |
| **Ledger scan** | Photo of a handwritten bill or khata page → editable rows → saved into sales | Gemini vision with a strict JSON schema, Hindi/English handwriting, and a check that the page total matches the rows read |
| **6 demo businesses** | Kirana store, medical store, gym, clinic, coaching centre and salon, each with 6 months of realistic data (Diwali rush, monsoon fevers, admission season, wedding season, slow payers, low stock). Wording adapts to the business: members, patients, students, pending fees | Seeded generators in `backend/app/demo_businesses.py` and `sample_data.py` |
| **Accounts** | Sign up, log in, and your data is still there next week. Each business sees only its own data | JWT auth, PBKDF2 password hashing, Postgres on Cloud SQL, files in Cloud Storage |

### Screenshots (live app, real Gemini answers)

**Dashboard** (Sharma Medical Store demo): KPIs, AI-written weekly suggestions, trends, udhaar and stock alerts
![Dashboard](docs/screenshots/dashboard.jpg)

**Ask Aankdo** (FitZone Gym demo): the answer, an auto-picked chart, and the exact pandas code that produced the numbers
![Chat](docs/screenshots/chat.jpg)

**Ledger scan:** a photo of a bill becomes editable rows. Dates are read the Indian way, udhaar is detected, and the page total is cross-checked. Try it with `samples/sample_khata_bill.jpg`.
![Ledger scan](docs/screenshots/ledger-scan.jpg)

## Architecture

```mermaid
flowchart LR
    U[Owner's browser<br/>React + Recharts] -->|REST /api| API[FastAPI on Cloud Run]
    API --> DB[(Cloud SQL<br/>Postgres: users, datasets)]
    API --> GCS[(Cloud Storage<br/>uploaded files)]
    API --> INS[Insights engine<br/>pandas]
    API --> AG[Analyst agent]
    AG -->|1. schema + question| G[Gemini API]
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
- **One container, permanent data.** FastAPI serves both the API and the built React app, so deployment is a single Cloud Run service that scales to zero when idle. Accounts live in Postgres (Cloud SQL, connected over the Cloud SQL Unix socket) and files in a Cloud Storage bucket, so nothing is lost when Cloud Run restarts or redeploys. Locally, the same code falls back to SQLite and a `data/` folder with no setup (`storage.py`, `db.py`).
- **Demo accounts clean themselves up.** Each "Try a demo" click creates a throwaway account; demo accounts older than 24 hours are deleted along with their files.

## Tech stack

**Backend:** Python 3.12, FastAPI, pandas, SQLAlchemy (Postgres on Cloud SQL, SQLite locally), PyJWT, Google Gen AI SDK (Gemini via AI Studio or Vertex AI)
**Frontend:** React 19, Vite, React Router, Recharts, hand-written CSS
**Cloud:** Docker, Google Cloud Run, Cloud SQL (Postgres 16), Cloud Storage, Secret Manager, Cloud Build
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

   The script enables the required APIs, creates a small Cloud SQL Postgres instance and a Cloud Storage bucket (first run only), keeps the database password and login-signing key in Secret Manager, builds the Docker image with Cloud Build, and deploys to Singapore (`asia-southeast1`, which supports custom domains). It prints the live URL at the end.

   *Why an API key and not Vertex AI?* Free-trial billing accounts get only a small Gemini quota on Vertex AI. The key comes from a separate project with no billing attached, so it stays on Gemini's free tier. `llm.py` supports both, so switching later just means setting `GOOGLE_GENAI_USE_VERTEXAI=true`.

**Cost:** Cloud Run scales to zero when unused and `--max-instances 2` caps spending. The smallest Cloud SQL instance (`db-f1-micro`, 10 GB HDD) costs about $9–10 a month, which the trial credit covers. Storage costs are a few cents.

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
│   │   ├── demo_businesses.py # pharmacy, gym, clinic, coaching, salon demos
│   │   ├── storage.py       # Cloud Storage or local folder for files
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

- **Free-tier AI can be busy.** Gemini's free tier sometimes returns "high demand" errors. `llm.py` retries and falls back across models (`AANKDO_MODEL` is a comma-separated list) so most questions still get answered.
- **Sandbox has no time limit.** The AST checks block dangerous code, but a slow query could still run long. Next step: run analysis in a separate worker process with a timeout.
- **Roadmap:** WhatsApp interface, automated udhaar reminders, demand forecasting for reorders, Tally/Vyapar import, and multi-branch businesses.

---
Built by Nishnat Dangoria · [github.com/NitKami](https://github.com/NitKami)

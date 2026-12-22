# Setup and configuration

> Technical reference for [Hidden Opportunities Agent](../README.md).

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- (Optional) Anthropic or OpenAI API key for LLM-powered proposals

### 1. Install backend

```bash
git clone https://github.com/OctavioPB/Hidden_Opportunities_Agent.git
cd Hidden_Opportunities_Agent

python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Install frontend

```bash
cd frontend
npm install
cd ..
```

### 3. Configure (optional)

```bash
# Create a .env file in the project root — all settings have safe defaults
cp .env.example .env   # or create manually (see Configuration below)
```

The app runs fully in demo mode with no `.env` file at all.

### 4. Seed the database

```bash
python scripts/seed_db.py
python scripts/run_detection.py
```

This creates `data/db/opportunities.db` with 80 synthetic clients (75 random plus 5 fixed demo scenarios), their KPI history and text signals, and about 60 detected opportunities.

### 5. Start both servers

**Terminal 1 — FastAPI backend:**
```bash
uvicorn backend.main:app --reload --port 8000
```

**Terminal 2 — React frontend:**
```bash
cd frontend
npm run dev
```

Open **http://localhost:5173** — the app starts on the **Opportunities** page.

### Windows shortcut

`run.bat` is provided to launch both processes together.

### Optional: train the ML model

```bash
python scripts/train_model.py
```

Produces `data/models/rf_model.joblib`. The scorer falls back to rule-only scoring when the model file doesn't exist. Use the same scikit-learn version to load it that trained it.

### Optional: run the full daily pipeline

```bash
python scripts/daily_job.py
```

## Configuration

All settings live in `config.py` and are sourced from environment variables via `.env`.

```dotenv
# ── Demo toggle ─────────────────────────────────────────────────
# true  → no external API calls; all I/O written to local JSONL files
# false → real SendGrid, HubSpot, WhatsApp, Stripe, Slack, etc.
DEMO_MODE=true

# ── LLM ─────────────────────────────────────────────────────────
LLM_PROVIDER=anthropic          # openai | anthropic
LLM_MODEL=claude-haiku-4-5-20251001
ANTHROPIC_API_KEY=sk-ant-...    # optional — enables LLM proposals + negotiation
OPENAI_API_KEY=sk-...           # optional — alternative provider

# ── Email ────────────────────────────────────────────────────────
SENDGRID_API_KEY=SG.xxx         # production only
EMAIL_FROM=agent@youragency.com

# ── Payments ─────────────────────────────────────────────────────
STRIPE_SECRET_KEY=sk_live_...   # production only

# ── CRM and WhatsApp (production only) ──────────────────────────
HUBSPOT_API_KEY=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_ACCESS_TOKEN=

# ── Notifications ────────────────────────────────────────────────
SLACK_WEBHOOK_URL=https://hooks.slack.com/...   # must be https
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# ── Scanned contracts ────────────────────────────────────────────
# Python of the Markdown Conversor environment (OCR runs there, as its own process)
TOMD_PYTHON=../Markdown-Conversor/.venv/Scripts/python.exe
REQUIRE_CONTRACT_CONSENT=false   # true: unattended sends need a confirmed grant

# ── Synthetic data ───────────────────────────────────────────────
SYNTHETIC_CLIENT_COUNT=75
SYNTHETIC_SEED=42               # fixed seed for reproducible demo data
```

Every variable is listed in [MODULE_REFERENCE.md](MODULE_REFERENCE.md#configuration).

**Minimum config for full demo (no API keys needed):**
```dotenv
DEMO_MODE=true
```

**Minimum config to enable LLM proposals + negotiation:**
```dotenv
DEMO_MODE=true
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

## Docker

```bash
docker compose up --build
```

Open **http://localhost:8000**. One container seeds the demo data on first start, then serves the API and
the built React app on the same port. `./data` and `./logs` are mounted, so the database survives restarts;
delete `data/db` to start over. Settings come from `.env` if it exists. Contract OCR is not available in the
container (it needs the separate Markdown Conversor environment), so the Contracts page shows upload as
unavailable.

---

*All client data in this system is synthetic. No real emails, CRM records, WhatsApp messages, or payments are created in demo mode.*

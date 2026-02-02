# Doffin Scout

Norwegian public tender monitoring and strategic analysis tool. Monitors the Doffin API for IT/Marketing tenders and performs automated "Lead Bid Strategist" analysis.

## Architecture

```
backend/               Python/FastAPI backend
  app/
    api/routes.py      REST API endpoints
    core/              Config, database
    models/            SQLAlchemy models
    schemas/           Pydantic schemas
    parsers/           eForms UBL XML parser
    services/
      doffin_client    Doffin API integration
      analyst_engine   3-phase analysis (Kill-Check, Scoring, Risk)
      llm_service      Claude/Gemini strategic analysis
      pipeline         Fetch → Parse → Analyze → Store → Notify
      scheduler        APScheduler polling (every 6h)
      notification     Slack + Email alerts
frontend/              React/TypeScript dashboard
  src/
    pages/             Watchlist + Tender analysis view
    components/        StatsBar, WatchlistTable, PollControls
    services/api.ts    API client
```

## Analysis Pipeline

Each tender goes through three phases:

1. **Phase A — Kill-Check**: Scans Kvalifikasjonskrav for revenue, certification, and location requirements. Flags disqualifiers against your agency profile.
2. **Phase B — Scoring Matrix**: Extracts Tildelingskriterier weightings (Price, Quality, Environment). Identifies FOA § 7-9 "30% Green Rule" compliance.
3. **Phase C — Risk Detection**: Finds "Poison Pills" (incumbent locks, vague requirements) and "Golden Nuggets" (innovation/quality advantages).

Results feed into an LLM (Claude or Gemini) that produces a Senior Consultant Summary with verdict, strategy angle, and Q&A prep questions.

## Setup

### Prerequisites

- Python 3.12+
- Node.js 20+
- Doffin API subscription key (from https://dof-notices-prod-api.developer.azure-api.net/)
- Anthropic or Gemini API key (optional, for LLM analysis)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Edit with your keys
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Docker

```bash
cp backend/.env.example backend/.env  # Edit with your keys
docker compose up --build
```

The app runs at http://localhost:8000.

## Configuration

All settings are in `backend/.env`:

| Variable | Description |
|---|---|
| `DOFFIN_SUBSCRIPTION_KEY` | Ocp-Apim-Subscription-Key for production API |
| `LLM_PROVIDER` | `anthropic` or `gemini` |
| `ANTHROPIC_API_KEY` | Claude API key |
| `GEMINI_API_KEY` | Gemini API key |
| `AGENCY_ANNUAL_REVENUE` | Your agency revenue (for kill-check) |
| `AGENCY_CERTIFICATIONS` | Comma-separated certifications |
| `POLL_INTERVAL_HOURS` | Polling frequency (default: 6) |
| `SLACK_WEBHOOK_URL` | Slack incoming webhook for alerts |
| `SMTP_HOST` / `SMTP_USER` | Email notification settings |

## API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/api/tenders` | List tenders (paginated, filterable) |
| GET | `/api/tenders/{id}` | Tender detail with full analysis |
| POST | `/api/tenders/{id}/reanalyze` | Re-run analysis on a tender |
| POST | `/api/poll` | Trigger manual Doffin poll |
| GET | `/api/status` | Scheduler and system status |
| GET | `/api/stats` | Dashboard statistics |

## CPV Codes Monitored

- `72000000-5` — IT services
- `79340000-9` — Advertising and marketing
- `48000000-8` — Software packages / Information systems
- `72200000-7` — Software programming / Consultancy

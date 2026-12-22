# Module reference

> Technical reference for [Hidden Opportunities Agent](../README.md). The names, flags and paths on this
> page are checked against the code by `tests/test_docs.py`.

## Layout

```
config.py                    Central configuration, read from the environment

backend/
  main.py                    FastAPI app: 15 routers, startup migrations, error mapping
  routers/                   One thin router per domain
    opportunities.py  proposals.py  pilot.py  negotiations.py  follow_ups.py
    analytics.py  churn.py  crm.py  seasonal.py  text_signals.py  ml_model.py
    alerts.py  accuracy.py  clients.py  contracts.py

src/
  db/schema.py               Schema (12 tables), indexes, init_db(), migrate_db()
  synthetic/generator.py     Synthetic clients, metrics and messages
  data_sources/              Read-only adapters (all read the same SQLite database)
    google_analytics.py  meta_ads.py  email_marketing.py  seo.py  crm.py  text_signals.py
  agents/                    Business logic
    rules.py  scorer.py  proposal_generator.py  auto_sender.py  email_sender.py
    feedback_loop.py  negotiator.py  payment_link.py  follow_up_engine.py
    churn_escalation.py  propensity_ranker.py  seasonal_engine.py  analytics_engine.py  alerts.py
  contracts/                 Scanned-contract intake
    ocr.py  bridge.py  extract.py  store.py  consent.py
  integrations/              hubspot.py  whatsapp.py
  nlp/                       signal_extractor.py  pipeline.py
  ml/                        dataset.py  model.py  explainer.py  inference.py
  jsonl.py  webhooks.py      Append-only logs; Slack webhook helper
  ui/                        Legacy Streamlit UI (superseded by frontend/)

frontend/src/
  App.tsx                    State-based page switch
  pages/                     12 pages, one per screen
  components/                Nav  Footer  Eyebrow
  hooks/useTheme.ts          Light/dark theme
  services/api.ts            Typed HTTP client for every router
  test/                      Fake backend and fixtures for the UI tests

scripts/                     seed_db  run_detection  train_model  process_text  daily_job
                             make_synthetic_contracts
tests/                       pytest suite
data/                        db/ (SQLite), models/, synthetic/, exports/, contracts/  (generated)
logs/                        Demo-mode output, one JSONL file per integration  (generated)
planning/                    Governance policy, roadmap, original plan
docs/                        This documentation
```

## Database

| Table | Purpose |
|---|---|
| `clients` | Master data, propensity tier, preferred channel, WhatsApp and CRM ids |
| `client_metrics` | Time series of KPIs per client |
| `opportunities` | Detected opportunities with rule score and ML probability |
| `proposals` | Drafts through to paid, with the payment link |
| `feedback_log` | Client reply outcomes and revenue |
| `text_signals` | Signals extracted from emails, calls and notes |
| `negotiation_log` | Negotiation threads |
| `follow_up_queue` | Scheduled follow-up emails |
| `churn_escalation_log` | Churn escalations |
| `analytics_snapshots` | Weekly ROI snapshots |
| `crm_sync_log` | CRM sync history |
| `contracts` | Scanned contracts, extracted suggestions and confirmed terms |

Alerts are not in the database: they are appended to `logs/alerts.jsonl`.

## Configuration

Read from the environment (and `.env`) by `config.py`; placeholders ending in `...` count as unset.

| Variable | Default | Purpose |
|---|---|---|
| `DEMO_MODE` | `true` | Log outbound actions instead of calling providers |
| `DB_PATH` | `data/db/opportunities.db` | SQLite file |
| `LLM_PROVIDER`, `LLM_MODEL` | `openai`, `gpt-3.5-turbo` | LLM selection |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` | empty | Enable the LLM |
| `SENDGRID_API_KEY`, `EMAIL_FROM` | empty, `agent@demo.local` | Email (production) |
| `SLACK_WEBHOOK_URL` | empty | Slack alerts; must be `https://` |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | empty | Telegram alerts |
| `STRIPE_SECRET_KEY` | empty | Payment links (production) |
| `HUBSPOT_API_KEY` | empty | CRM write-back (production) |
| `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_TEMPLATE_NAME` | empty | WhatsApp (production) |
| `DASHBOARD_URL` | `http://localhost:5173` | Link in outbound alerts |
| `TOMD_PYTHON` | empty | Python of the Markdown Conversor environment; enables contract OCR |
| `TOMD_TIMEOUT_SECONDS`, `MAX_CONTRACT_MB` | `300`, `10` | Contract conversion limits |
| `REQUIRE_CONTRACT_CONSENT` | `false` | Unattended sends need a confirmed grant |
| `SYNTHETIC_CLIENT_COUNT`, `SYNTHETIC_SEED` | `75`, `42` | Demo data size and reproducibility |

## Agents

### `rules.py`: detection

```python
from src.agents.rules import evaluate, evaluate_top

results = evaluate(metrics)       # every rule that fired, best first
best = evaluate_top(metrics)      # the single best, or None
```

Seven threshold rules. Each `OpportunityResult` carries `opportunity_type`, `score`,
`suggested_price`, `rationale` and `triggered_signals`. A metric that is `None` is treated as missing.
Thresholds are in `rules.T`; the conditions are listed in [APPLIED_AI.md](APPLIED_AI.md#2-detection-rules).

### `scorer.py`: portfolio scoring

```python
from src.agents.scorer import score_all_clients, persist_opportunities, invalidate_cache

results = score_all_clients()        # cached for five minutes
persist_opportunities(results)       # upserts into `opportunities`, then clears the cache
```

Order: rules, then `0.55 × ML probability × 100 + 0.45 × rule score` when a model exists, then the
feedback modifier, then the seasonal multiplier. Sorted by propensity tier, then score.

### `feedback_loop.py`: client replies

```python
from src.agents.feedback_loop import record_client_reply

result = record_client_reply(proposal_id, "accepted", notes="...", simulated=True)
```

| Intent | Proposal / opportunity | Side effects |
|---|---|---|
| `accepted` | accepted / closed | Meeting logged, payment link, CRM deal, follow-ups cancelled |
| `rejected` | rejected / rejected | Follow-ups cancelled |
| `too_expensive` | stays `sent` | Negotiation starts; follow-ups cancelled |
| `need_more_info` | stays `sent` | Flag for a person |
| `ignored` | stays `sent` | Two follow-ups scheduled |
| `escalated` | rejected / escalated | Account manager alerted; follow-ups cancelled |

Every reply is also written to `feedback_log` and `logs/feedback.jsonl`.

### `follow_up_engine.py`: follow-ups

```python
from src.agents.follow_up_engine import schedule_follow_up, process_due_follow_ups

entries = schedule_follow_up(proposal_id)    # two entries, or [] if one already ran or is pending
sent = process_due_follow_ups()              # called by the daily job
```

Turn 1 (`roi_focus`) is due 7 days later, turn 2 (`final_reminder`) at 14 days. Entries whose proposal
is resolved, or whose client's contract refuses automated messages, are cancelled instead of sent. A
failed send stays pending for the next run.

### `negotiator.py`: price negotiation

```python
from src.agents.negotiator import start_negotiation, process_client_reply, kill_negotiation

offer = start_negotiation(proposal_id)                       # turn 1: 10% off
reply = process_client_reply(proposal_id, "Ok, deal")        # accepted: payment link at that price
kill_negotiation(proposal_id, reason="manual_kill_switch_ui")
```

Agent turns offer 10%, 15% and 20% off; after the third the thread is escalated to the account manager.
Client intent comes from keyword rules (negations such as "can't accept" are not acceptance), or from an
LLM when a key is configured. Replies are written to the thread; nothing is delivered to the client.

### `auto_sender.py`, `email_sender.py`: autonomy and delivery

```python
from src.agents.auto_sender import get_autonomy_tier, process_auto_send_queue
from src.agents.email_sender import send_proposal_email

tier = get_autonomy_tier(score=92, suggested_price=150, opportunity_type="reactivation")   # "C"
send_proposal_email(proposal_id)
```

| Tier | Condition |
|---|---|
| A | score below 70 |
| B | score 70 or more and not tier C |
| C | score ≥ 90, price ≤ $200 ($150 for reactivation), and a repeat client (reactivation is exempt) |

Every send is checked against the client's confirmed contract. If the client prefers WhatsApp and has
opted in, a WhatsApp message is sent as well.

### Other agents

| Module | Main functions |
|---|---|
| `proposal_generator.py` | `generate_proposal`, `generate_proposals_for_all`, `approve_proposal`, `reject_proposal`, `update_proposal_body` |
| `payment_link.py` | `create_payment_link`, `record_payment_received`, `list_payment_links` |
| `churn_escalation.py` | `run_churn_scan` (7-day de-duplication), `get_escalation_log` |
| `propensity_ranker.py` | `update_client_propensity_tiers` (acceptance rate of the last 20 replies) |
| `seasonal_engine.py` | `get_seasonal_multiplier`, `get_upcoming_events`, `apply_seasonal_boosts` |
| `analytics_engine.py` | `get_analytics_summary`, `save_analytics_snapshot` |
| `alerts.py` | `dispatch`, `format_slack_message`, `format_telegram_message` |

```python
from src.agents.churn_escalation import run_churn_scan
from src.agents.propensity_ranker import update_client_propensity_tiers
from src.agents.analytics_engine import get_analytics_summary

escalated = run_churn_scan()                    # list of escalation records
counts = update_client_propensity_tiers()       # {"high": n, "medium": n, "low": n}
summary = get_analytics_summary(period_days=30)
```

## Contracts

```python
from src.contracts.store import create_contract, confirm_contract, upcoming_renewals
from src.contracts.consent import check_may_message
from src.contracts.extract import extract_fields

fields = extract_fields(markdown)                 # suggestions plus the text each came from
check_may_message(client_id, unattended=True)     # raises ConsentError when not allowed
```

`ocr.convert_pdf` runs the Markdown Conversor (`tomd`) in a separate process. Nothing extracted applies
until `confirm_contract` records a reviewer's name. See [ARCHITECTURE.md](ARCHITECTURE.md#8-contract-intake).

## Integrations

```python
from src.integrations.hubspot import create_deal, log_activity
from src.integrations.whatsapp import send_whatsapp_proposal, set_channel_preference
```

In demo mode they write to `logs/crm_sync.jsonl` and `logs/whatsapp.jsonl`. With `DEMO_MODE=false`
they call the HubSpot CRM API v3 and the WhatsApp Cloud API.

## Text and ML

```python
from src.nlp.signal_extractor import extract_signals
from src.nlp.pipeline import run_pipeline
from src.ml.dataset import build_dataset
from src.ml.model import train, load_model
from src.ml.inference import predict_for_all, update_ml_scores

signals = extract_signals("The price is too high", use_llm=False)
summary = run_pipeline(use_llm=False)        # processes rows with no sentiment yet
X, y, names = build_dataset()
metadata = train(X, y, feature_names=names)  # saves data/models/rf_model.joblib
update_ml_scores(predict_for_all())
```

`extract_signals` returns `sentiment`, `mentions_price`, `asks_for_results`, `churn_risk`,
`urgency_signal`, `interest_signal` and `extraction_mode`. The LLM path is used only when `DEMO_MODE` is
off; the API and the daily job always run keyword mode.

The model has 18 features: `ctr`, `bounce_rate`, `pages_per_session`, `conversion_rate`,
`organic_traffic`, `roas`, `ad_spend_monthly`, `email_open_rate`, `keyword_rankings`, `days_inactive`,
five text-signal features (`sentiment_score`, `mentions_price`, `asks_for_results`, `churn_risk`,
`urgency_signal`), and `account_age_days`, `industry_code`, `opportunity_type_code`.

## Scripts

```bash
python scripts/seed_db.py --reset                       # drop and recreate the demo data
python scripts/run_detection.py --demo-only --min-score 70
python scripts/run_detection.py --client demo-001       # score one client
python scripts/train_model.py --no-augment --cv-folds 3
python scripts/process_text.py --reprocess --quiet
python scripts/make_synthetic_contracts.py              # sample scanned contracts
python scripts/daily_job.py --dry-run
```

| Script | Flags |
|---|---|
| `seed_db.py` | `--reset` |
| `run_detection.py` | `--demo-only`, `--save`, `--client`, `--min-score` |
| `train_model.py` | `--no-augment`, `--cv-folds`, `--quiet` |
| `process_text.py` | `--reprocess`, `--use-llm`, `--quiet` |
| `daily_job.py` | `--demo-only`, `--channel slack\|telegram\|both`, `--dry-run`, `--no-proposals`, `--no-auto-send`, `--no-nlp`, `--no-churn`, `--no-follow-ups`, `--proposal-min-score` |

**Daily job steps:** score every client; persist opportunities; dispatch alerts for scores of 60 or
more; generate proposals at or above the minimum score (default 70); process the auto-send queue; run
the text pipeline; run the churn scan; process due follow-ups; update propensity tiers; save a weekly
snapshot on Fridays. No scheduler is shipped; run it from cron or Task Scheduler.

## Log files

Demo mode writes one append-only file per integration under `logs/`: `sent_emails.jsonl`,
`follow_ups.jsonl`, `crm_sync.jsonl`, `whatsapp.jsonl`, `churn_escalations.jsonl`, `alerts.jsonl`,
`calendar_events.jsonl`, `feedback.jsonl`, `escalations.jsonl`, `negotiations.jsonl` and
`payment_links.jsonl`.

# Features and governance

> Technical reference for [Hidden Opportunities Agent](../README.md).

## What It Does

The agent runs a continuous pipeline over a portfolio of agency clients:

```
Daily Pipeline (scripts/daily_job.py)
    │
    ▼
[Data Sources] ──► [Rules Engine + ML Model] ──► [Seasonal Boost] ──► [Propensity Rank]
                                                          │
                                                          ▼
                                               [Proposal Generator (LLM)]
                                                          │
                                              ┌───────────┴────────────┐
                                              ▼                        ▼
                                     [Tier B: Human             [Tier C: Auto-Send
                                      Approval UI]               + BCC Manager]
                                              │
                                              ▼
                                      [Client Reply]
                                              │
                             ┌────────────────┼─────────────────┐
                             ▼                ▼                  ▼
                        [Accepted]     [Too Expensive]      [Ignored]
                             │                │                  │
                             ▼                ▼                  ▼
                    [CRM Write-Back  [Negotiation Engine   [Follow-Up
                    + Payment Link]   (LLM, 3 turns)]       Sequence]
```

**7 opportunity types detected:**

| Type | Fires when | Price |
|---|---|---|
| Landing Page Optimization | CTR above 4%, bounce rate above 70% and fewer than 2 pages per session | $350 |
| SEO Content Package | Over 1,000 organic visits a month, fewer than 20 ranked keywords and conversion below 1.5% | $500 |
| Retargeting Campaign | Ad spend above $2,000 a month with ROAS below 2.5 | $400 |
| Email Automation | Email open rate below 15% | $300 |
| Express Reactivation | Client inactive for 45 days or more | $150 |
| Conversion Rate Audit | CTR above 5% but conversion below 1% | $250 |
| Ad Budget Expansion | ROAS above 4 with monthly ad spend under $800 | $200 |

## Platform Features

Seven features extend the core detect → propose → approve cycle into a closed-loop revenue system:

### Feature 1 — Automated Follow-Up Sequences

When a client ignores a proposal, the agent schedules two follow-up emails: an ROI reminder 7 days later and a final note at 14 days. The sequence is cancelled as soon as the proposal is resolved (accepted, rejected, too expensive or escalated), and never restarts once it has run.

- **Engine:** `src/agents/follow_up_engine.py`
- **API:** `GET /api/follow-ups`, `POST /api/follow-ups/schedule`, `POST /api/follow-ups/process`
- **UI:** "Follow-Ups" tab in Proposals page
- **Demo mode:** emails logged to `logs/follow_ups.jsonl`

### Feature 2 — Executive ROI Dashboard

Aggregates pipeline value, revenue realized, acceptance rate, time saved, and per-type breakdowns across configurable rolling windows. Weekly snapshots are stored for trend charts.

- **Engine:** `src/agents/analytics_engine.py`
- **API:** `GET /api/analytics/summary?period_days=N`, `POST /api/analytics/snapshot`
- **UI:** Analytics → ROI Dashboard page

### Feature 3 — Churn Prevention Escalation Engine

Scans text signals daily for clients with active churn risk or urgency flags and records an escalation for the account manager (once per client every 7 days). A retention check-in message is drafted into the log; no proposal is created.

- **Engine:** `src/agents/churn_escalation.py`
- **API:** `POST /api/churn/scan`, `GET /api/churn/escalations`
- **UI:** "Churn" tab in Text Signals page — "Run Churn Scan" button + escalation log
- **Demo mode:** escalations logged to `logs/churn_escalations.jsonl`; with `DEMO_MODE=false` a Slack message is posted

### Feature 4 — Client Propensity Tiers

Each client is scored by their historical proposal acceptance rate and classified into High / Medium / Low propensity tiers. Tier badges appear on every opportunity card; a filter lets account managers focus on the highest-propensity accounts.

- **Engine:** `src/agents/propensity_ranker.py`
- **API:** `POST /api/propensity/update`, `GET /api/propensity/clients`
- **UI:** Propensity badge + filter dropdown in Opportunities page
- **Schema:** `propensity_score`, `propensity_tier`, `propensity_updated_at` columns on `clients`

### Feature 5 — CRM Write-Back (HubSpot)

Accepted proposals are pushed to HubSpot as closed-won deals, keeping CRM deal stages in sync with agent activity. The sync log is viewable in the Proposals page.

- **Integration:** `src/integrations/hubspot.py`
- **API:** `GET /api/crm/sync-log`, `POST /api/crm/sync`
- **Trigger:** `feedback_loop.py` on `INTENT_ACCEPTED`
- **Demo mode:** deal records logged to `logs/crm_sync.jsonl`

### Feature 6 — Seasonal Opportunity Calendar

Score multipliers depend on the opportunity type and the month, from ×1.08 to ×1.20: for example ad budget expansion in September and October (×1.20) and retargeting in July, October and November (×1.18). Upcoming marketing events appear in an expandable calendar panel on the Opportunities page; an event whose opportunity types have no multiplier that month shows ×1.00.

- **Engine:** `src/agents/seasonal_engine.py`
- **API:** `GET /api/seasonal/upcoming?weeks=N`, `GET /api/seasonal/boosts`
- **UI:** "▸ Seasonal Calendar" toggle in Opportunities page
- **Integration:** Applied as a post-score multiplier in `scorer.py` (does not affect ML training)

### Feature 7 — WhatsApp Business Outreach Channel

When a proposal is sent to a client whose `preferred_channel` is `whatsapp` and who has opted in, the agent also sends a WhatsApp message. The email always goes out. A client is opted in by setting a WhatsApp number through the channel endpoint.

- **Integration:** `src/integrations/whatsapp.py`
- **API:** `PATCH /api/clients/channel`, `GET /api/whatsapp/log`
- **Demo mode:** messages logged to `logs/whatsapp.jsonl`
- **Schema:** `whatsapp_number`, `whatsapp_opted_in`, `preferred_channel` on `clients`

## Sprint History

| Sprint | Focus | Key Deliverable |
|---|---|---|
| 0 | Foundation | SQLite schema, synthetic data generator (75 clients), data source adapters |
| 1 | Detection | Rule-based engine (7 rules), opportunity scoring |
| 2 | Alerting | Slack/Telegram dispatcher, alert feed UI, accuracy measurement |
| 3 | Proposals | LLM proposal generator (7 templates), Approve/Reject/Edit UI, GOVERNANCE.md |
| 4 | Autonomy | SendGrid sender, feedback loop, 3-tier autonomy engine, pilot cycle UI |
| 5 | ML | RandomForestClassifier + SHAP, 18-feature dataset, blended scoring (55% ML + 45% rules) |
| 6 | NLP | Text signal extraction (6 signals), batch NLP pipeline, text signals dashboard |
| 7 | Negotiation | Multi-turn LLM negotiation, Stripe payment links, kill-switch UI |
| ROADMAP | React migration + 7 features | React 18 + FastAPI migration; Follow-Up Sequences, ROI Dashboard, Churn Escalation, Propensity Tiers, CRM Write-Back, Seasonal Calendar, WhatsApp Channel |

## Demo Mode vs Production

Every module checks `config.DEMO_MODE` at call time and takes a different path:

| Feature | Demo Mode (`DEMO_MODE=true`) | Production Mode (`DEMO_MODE=false`) |
|---|---|---|
| Data sources | SQLite synthetic data | **Not implemented.** The adapters read the same database; the real endpoints are only documented in each module |
| Email sending | `logs/sent_emails.jsonl` | SendGrid API |
| Follow-up emails | `logs/follow_ups.jsonl` | SendGrid API |
| HubSpot CRM sync | `logs/crm_sync.jsonl` | HubSpot CRM API v3 |
| WhatsApp outreach | `logs/whatsapp.jsonl` | WhatsApp Business Cloud API |
| Churn escalations | `logs/churn_escalations.jsonl` | Slack webhook (https only) |
| Slack alerts | `logs/alerts.jsonl` | Slack webhook |
| LLM proposals | Template, or an LLM paragraph **if a key is set** (demo mode does not block the LLM) | Claude Haiku or GPT-3.5 |
| Stripe links | Placeholder URL (`buy.stripe.com/demo/...`) | Real Stripe Payment Link; a Stripe error raises instead of returning a placeholder |
| Negotiation | Template responses | LLM-generated (Claude Haiku) |
| Calendar | `logs/calendar_events.jsonl` | **Not implemented** (raises `NotImplementedError`) |
| Contracts | Upload and review work | Upload is refused until the API has authentication |

Demo-mode log files mirror the payloads a provider would receive, so the flow can be reviewed without external accounts. Only the providers listed above are implemented; the rest are described in each module's docstring.

## Autonomy Tiers & Governance

See [`GOVERNANCE.md`](../planning/GOVERNANCE.md) for the full policy.

| Tier | Condition (`auto_sender.get_autonomy_tier`) | Action |
|---|---|---|
| **A** | score below 70 | Draft only |
| **B** | score 70 or more, and not tier C | A person approves in the Proposals page |
| **C** | score ≥ 90, price ≤ $200 ($150 for reactivation), and a repeat client (reactivation is exempt) | Sent by the auto-send queue, account manager in BCC |

**Negotiation:** three agent turns offering 10%, 15% and 20% off, then escalation to the account
manager. A kill switch on the Negotiation page ends a thread at any time.

**Contract consent:** a client whose confirmed contract refuses automated messages is never sent
anything; see Scanned Contracts below.

**Policy that is not enforced by code.** `planning/GOVERNANCE.md` states more than the code does:
a 15% discount ceiling (the third negotiation turn offers 20%), a 30-minute cancellation window before
autonomous sends, a limit on contacts per client, an opt-out in every message, and anonymising client
data before LLM calls. The list of gaps is in [KNOWLEDGE_LEARNED.md](KNOWLEDGE_LEARNED.md#71-governance-gaps).

## Scanned Contracts (OCR)

Upload a scanned contract, check the suggested consent and renewal terms against the scan, and confirm
them. Only confirmed values take effect: a refusal of automated messages blocks every send to that
client, and renewals appear with their notice deadline.

OCR runs locally through the separate **Markdown Conversor** project (`tomd`, Python 3.12, Tesseract), as
its own process:

```bash
# .env
TOMD_PYTHON=../Markdown-Conversor/.venv/Scripts/python.exe    # .venv/bin/python on Linux/macOS

python scripts/make_synthetic_contracts.py    # sample scans in data/synthetic/contracts/
```

Then open **Deal Pipeline → Contracts**. Use synthetic contracts only: the API has no authentication,
and upload is refused when `DEMO_MODE=false`.

- **Consent gate:** a confirmed refusal blocks proposal emails, follow-ups, WhatsApp and autonomous sends,
  and cancels queued follow-ups. With `REQUIRE_CONTRACT_CONSENT=true`, unattended sends also need a
  confirmed grant. A client with no confirmed contract behaves as before.
- **Safeguards:** a poor OCR read never suggests "consents", and a warning appears when the client's name
  is not in the document.
- **Renewals:** each confirmed contract shows its next renewal and the last day to give notice.

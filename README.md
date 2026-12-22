# Hidden Opportunities Agent

> **Find the next sale inside the clients you already have, and get the proposal drafted for you.**

[![CI](https://github.com/OctavioPB/Hidden_Opportunities_Agent/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/OctavioPB/Hidden_Opportunities_Agent/actions/workflows/ci.yml)
![Status: Working prototype](https://img.shields.io/badge/status-Working%20prototype-C8982A?style=flat-square)
![Python 3.11+](https://img.shields.io/badge/Python%203.11%2B-003366?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-003366?style=flat-square)
![React 18](https://img.shields.io/badge/React%2018-003366?style=flat-square)
![scikit-learn](https://img.shields.io/badge/scikit--learn-003366?style=flat-square)
![Claude](https://img.shields.io/badge/Claude-003366?style=flat-square)
![License: Proprietary](https://img.shields.io/badge/license-Proprietary-555555?style=flat-square)

An AI agent for marketing agencies. It reviews client data every day, detects which clients would benefit from another service, explains why, and prepares a personalized proposal. People stay in control of what is sent.

## The problem

Agencies hold signals that a client needs more help, such as a landing page that does not convert or a campaign ready for more budget. Account managers rarely have time to check every client every day, so opportunities and early signs of losing a client go unnoticed.

## What it does

| Feature | What it gives you |
|---|---|
| **Opportunity detection** | Seven types, ranked by confidence, each with its reason |
| **Proposal drafts** | Personalized text to approve, edit or reject |
| **Follow-up** | Two reminders, cancelled as soon as the client answers |
| **Negotiation** | A fixed ladder of discounts (10%, 15%, 20%), then a person, with an off switch |
| **Churn alerts** | Warnings when a client's messages suggest they may leave |
| **ROI dashboard** | Pipeline, revenue and acceptance rate |
| **Contract reading** | Consent and renewal terms suggested from scanned contracts, confirmed by a person; a refusal blocks sending |

### How much autonomy it has

| Level | When | What happens |
|---|---|---|
| **A** | Score below 70 | Draft only |
| **B** | Score 70 or more | A person must approve |
| **C** | Score 90 or more, price up to $200, repeat client | Sent automatically |

A client whose confirmed contract refuses automated messages is never sent anything. A cancellation window before automatic sends is planned, not built.

## See it in action

Clients, replies and figures are synthetic.

| | |
|---|---|
| ![Opportunities](docs/img/opportunities.png)<br>**Opportunities**, with the reason for each | ![Proposals](docs/img/proposals.png)<br>**Proposals** waiting for approval |
| ![Negotiation](docs/img/negotiation.png)<br>**Negotiation** with an off switch | ![ROI dashboard](docs/img/roi-dashboard.png)<br>**ROI dashboard** |

More screens are in the [documentation index](docs/README.md).

## How it works

```mermaid
flowchart LR
    A[Client metrics<br/>and messages] --> B[Rules and<br/>ML model]
    B --> C[Ranked<br/>opportunities]
    C --> D[Proposal<br/>draft]
    D --> E{Approval<br/>level}
    E --> F[Client reply]
    F --> G[Follow-up, negotiation<br/>or closed deal]
```

## Quick start

You need Python 3.11+ and Node.js 18+. The demo works without API keys or a configuration file.

```bash
git clone https://github.com/OctavioPB/Hidden_Opportunities_Agent.git
cd Hidden_Opportunities_Agent
pip install -r requirements.txt
python scripts/seed_db.py && python scripts/run_detection.py
uvicorn backend.main:app --port 8000          # terminal 1
cd frontend && npm install && npm run dev      # terminal 2
```

Open `http://localhost:5173`. On Windows, `run.bat` starts both.

## Built with

Python · FastAPI · React · TypeScript · SQLite · scikit-learn · SHAP · Claude or OpenAI

## Status and limits

- Working prototype. In demo mode nothing leaves your machine: no real emails, payments or CRM records.
- The model was trained on synthetic clients, so its accuracy on a real portfolio is unknown.
- The API has no sign-in yet. Use it locally, and only with synthetic contracts.

## Documentation

| Document | What you will find |
|---|---|
| [Business value](docs/BUSINESS_VALUE.md) | The case for an agency |
| [Features](docs/FEATURES.md) | Every feature, autonomy rules, and demo versus production |
| [Setup](docs/SETUP.md) | Installation, configuration and Docker |
| [Architecture](docs/ARCHITECTURE.md) | How it fits together · [Module reference](docs/MODULE_REFERENCE.md) |
| [Applied AI](docs/APPLIED_AI.md) | Models, language AI and measured quality |
| [Engineering](docs/ENGINEERING.md) | Conventions · [Testing](docs/TESTING.md) · [Lessons learned](docs/KNOWLEDGE_LEARNED.md) |

## License

Proprietary. See [LICENSE](LICENSE). Use requires prior written approval.

---

<div align="center">

**OPB** · *From Pipeline to Decision*

[Octavio Pérez Bravo](https://github.com/OctavioPB) · Data & AI Strategy Architect

</div>

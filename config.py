"""
Central configuration for the Hidden Opportunities Agent.

DEMO_MODE (default: True) routes all external I/O to local files/stubs.
Set DEMO_MODE=false in .env only when connecting to real production services.
"""

import os
import sys
from pathlib import Path

# The agents log with characters such as "→", "…" and "Δ". On Windows, stdout
# that is redirected (log file, CI, a service wrapper) falls back to a legacy
# codepage and print() raises UnicodeEncodeError — after the DB writes are done,
# so the request fails although the action succeeded. Degrade to "?" instead.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(errors="replace")
        except (ValueError, OSError):
            pass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # python-dotenv not available — fall back to OS environment variables only.
    # This happens when the app is launched with the system Python instead of
    # the project venv. All settings still work via os.getenv() defaults.
    pass

# ── Paths ─────────────────────────────────────────────────────────────────────
ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = ROOT_DIR / os.getenv("DB_PATH", "data/db/opportunities.db")
SYNTHETIC_DIR = DATA_DIR / "synthetic"
EXPORTS_DIR = DATA_DIR / "exports"
LOGS_DIR = ROOT_DIR / "logs"

for _dir in (DATA_DIR / "db", SYNTHETIC_DIR, EXPORTS_DIR, LOGS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

def _secret(name: str) -> str:
    """
    Read a credential from the environment.

    The placeholders shipped in .env.example ("sk-...", "SG....",
    "https://hooks.slack.com/...") are treated as unset: otherwise copying the
    example file to .env makes the agents attempt real API calls with a fake
    key on every proposal, and wait for each one to fail.
    """
    value = os.getenv(name, "").strip()
    return "" if value.endswith("...") else value


# ── Demo toggle ───────────────────────────────────────────────────────────────
DEMO_MODE: bool = os.getenv("DEMO_MODE", "true").lower() == "true"

# ── LLM ───────────────────────────────────────────────────────────────────────
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "openai")
LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-3.5-turbo")
OPENAI_API_KEY: str = _secret("OPENAI_API_KEY")
ANTHROPIC_API_KEY: str = _secret("ANTHROPIC_API_KEY")

# ── Notifications ─────────────────────────────────────────────────────────────
SLACK_WEBHOOK_URL: str = _secret("SLACK_WEBHOOK_URL")
TELEGRAM_BOT_TOKEN: str = _secret("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID: str = _secret("TELEGRAM_CHAT_ID")

# ── Email ─────────────────────────────────────────────────────────────────────
SENDGRID_API_KEY: str = _secret("SENDGRID_API_KEY")
EMAIL_FROM: str = os.getenv("EMAIL_FROM", "agent@demo.local")

# ── CRM ───────────────────────────────────────────────────────────────────────
HUBSPOT_API_KEY: str = _secret("HUBSPOT_API_KEY")

# ── Contracts (scanned PDF intake) ────────────────────────────────────────────
# Python of the separate Markdown Conversor (`tomd`) environment, e.g.
# ../Markdown-Conversor/.venv/Scripts/python.exe — empty disables upload.
TOMD_PYTHON: str = os.getenv("TOMD_PYTHON", "").strip()
TOMD_TIMEOUT_SECONDS: int = int(os.getenv("TOMD_TIMEOUT_SECONDS", "300"))
MAX_CONTRACT_MB: int = int(os.getenv("MAX_CONTRACT_MB", "10"))
CONTRACTS_DIR = DATA_DIR / "contracts"
# false: only a confirmed refusal blocks messages. true: unattended sends
# (autonomous, follow-ups) also need a confirmed grant.
REQUIRE_CONTRACT_CONSENT: bool = os.getenv("REQUIRE_CONTRACT_CONSENT", "false").lower() == "true"

# ── Dashboard ─────────────────────────────────────────────────────────────────
# Base URL of the React UI, used for "View Dashboard" links in outbound alerts.
DASHBOARD_URL: str = os.getenv("DASHBOARD_URL", "http://localhost:5173")

# ── Payments ──────────────────────────────────────────────────────────────────
STRIPE_SECRET_KEY: str = _secret("STRIPE_SECRET_KEY")

# ── Synthetic data ────────────────────────────────────────────────────────────
SYNTHETIC_CLIENT_COUNT: int = int(os.getenv("SYNTHETIC_CLIENT_COUNT", "75"))
SYNTHETIC_SEED: int = int(os.getenv("SYNTHETIC_SEED", "42"))  # reproducible data

# ── Demo scenario ─────────────────────────────────────────────────────────────
# Fixed client IDs used in all demos and presentations (set during seeding).
DEMO_CLIENT_IDS: list[str] = []  # populated at runtime by seed script


def summary() -> dict:
    """Return a non-sensitive config summary for logging/UI display."""
    return {
        "demo_mode": DEMO_MODE,
        "llm_provider": LLM_PROVIDER,
        "llm_model": LLM_MODEL,
        "db_path": str(DB_PATH),
        "synthetic_clients": SYNTHETIC_CLIENT_COUNT,
        "synthetic_seed": SYNTHETIC_SEED,
    }

"""
The consent gate. Every path that sends a client a message the agent generated
calls check_may_message() first.

Only values a person confirmed count. The default policy blocks clients whose
confirmed contract REFUSES automated messages. With
REQUIRE_CONTRACT_CONSENT=true, unattended sends (autonomous, follow-ups) also
require a confirmed grant.
"""

from __future__ import annotations

import sqlite3

import config
from src.contracts.extract import DENIED, GRANTED, UNKNOWN
from src.db.schema import get_connection


class ConsentError(ValueError):
    """Sending to this client is not permitted by their contract."""


def consent_status(client_id: str) -> str:
    """
    From the most recently confirmed contract that states a position. A later
    contract that says nothing does not erase an earlier refusal.
    """
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT consent FROM contracts "
            "WHERE client_id=? AND status='confirmed' AND consent IN (?, ?) "
            "ORDER BY confirmed_at DESC, rowid DESC LIMIT 1",
            (client_id, GRANTED, DENIED),
        ).fetchone()
    except sqlite3.OperationalError as exc:
        # A database that predates the feature has no contracts, hence no refusals.
        # Any other database error must not let a message through.
        if "no such table" not in str(exc):
            raise
        row = None
    finally:
        conn.close()
    return row[0] if row else UNKNOWN


def blocked_reason(client_id: str, unattended: bool) -> str | None:
    status = consent_status(client_id)
    if status == DENIED:
        return "The client's confirmed contract refuses automated messages."
    if unattended and config.REQUIRE_CONTRACT_CONSENT and status != GRANTED:
        return "No confirmed contract grants consent for unattended messages."
    return None


def check_may_message(client_id: str, unattended: bool) -> None:
    reason = blocked_reason(client_id, unattended)
    if reason:
        raise ConsentError(reason)

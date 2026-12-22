"""
Contract records: intake, review and the renewal calendar.

Status: pending (extracted, no effect) → confirmed | rejected. A confirmed record
can be confirmed again to correct it, or rejected to withdraw it.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import config
from src.contracts import ocr
from src.contracts.extract import (
    DENIED,
    GRANTED,
    UNKNOWN,
    extract_fields,
    next_renewal,
    notice_deadline,
    plain_text,
)
from src.db.schema import get_connection

_FIELDS = ("consent", "effective_date", "renewal_date", "term_months", "notice_days", "auto_renews")


def create_contract(client_id: str, filename: str, content: bytes) -> dict:
    """Store the PDF, read it and keep the suggestions as a pending record."""
    conn = get_connection()
    exists = conn.execute("SELECT 1 FROM clients WHERE id=?", (client_id,)).fetchone()
    conn.close()
    if not exists:
        raise ValueError(f"Client {client_id!r} not found.")
    if not content.startswith(b"%PDF-"):
        raise ValueError("The file is not a PDF.")
    if len(content) > config.MAX_CONTRACT_MB * 1024 * 1024:
        raise ValueError(f"The file is larger than {config.MAX_CONTRACT_MB} MB.")

    contract_id = str(uuid.uuid4())
    config.CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    # The stored name is ours; the uploaded name is only ever displayed
    path = config.CONTRACTS_DIR / f"{contract_id}.pdf"
    path.write_bytes(content)
    try:
        result = ocr.convert_pdf(path)
    except Exception:
        path.unlink(missing_ok=True)
        raise

    suggested = extract_fields(result["markdown"])
    # A poor read can lose the words "does not", turning a refusal into a grant.
    # Never suggest "granted" from it; the sentence is still shown to the reviewer.
    if suggested["consent"] == GRANTED and ocr.quality_warnings(result["diagnostics"]):
        suggested["consent"] = UNKNOWN
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO contracts
            (id, client_id, filename, stored_name, uploaded_at, status,
             markdown, diagnostics, suggested)
        VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)
        """,
        (
            contract_id, client_id, Path(filename).name[:200] or "contract.pdf", path.name,
            datetime.now().isoformat(), result["markdown"],
            json.dumps(result["diagnostics"]), json.dumps(suggested),
        ),
    )
    conn.commit()
    conn.close()
    return get_contract(contract_id)


def _names_client(markdown: str, client_name: str) -> bool:
    """Whether the client's name appears, ignoring case, punctuation and line breaks."""
    def words(value: str) -> str:
        return " ".join(re.findall(r"\w+", value.casefold()))
    return f" {words(client_name)} " in f" {words(plain_text(markdown))} "


def _row_to_dict(row, include_text: bool) -> dict:
    record = dict(row)
    diagnostics = json.loads(record.pop("diagnostics") or "[]")
    record["warnings"] = ocr.quality_warnings(diagnostics)
    if not _names_client(record.get("markdown") or "", record["client_name"]):
        record["warnings"].append(
            f"The name “{record['client_name']}” was not found in the document: "
            "check that this contract belongs to this client."
        )
    record["ocr_used"] = any(d.get("code") == "pdf.ocr_applied" for d in diagnostics)
    record["suggested"] = json.loads(record.pop("suggested") or "{}")
    if record["auto_renews"] is not None:
        record["auto_renews"] = bool(record["auto_renews"])
    record.pop("stored_name", None)
    if not include_text:
        record.pop("markdown", None)
    return record


_SELECT = "SELECT ct.*, c.name AS client_name FROM contracts ct JOIN clients c ON c.id = ct.client_id"


def get_contract(contract_id: str) -> dict:
    conn = get_connection()
    row = conn.execute(f"{_SELECT} WHERE ct.id=?", (contract_id,)).fetchone()
    conn.close()
    if row is None:
        raise ValueError(f"Contract {contract_id!r} not found.")
    return _row_to_dict(row, include_text=True)


def list_contracts(client_id: str | None = None) -> list[dict]:
    conn = get_connection()
    where, params = (" WHERE ct.client_id=?", (client_id,)) if client_id else ("", ())
    rows = conn.execute(f"{_SELECT}{where} ORDER BY ct.uploaded_at DESC", params).fetchall()
    conn.close()
    return [_row_to_dict(r, include_text=False) for r in rows]


def contract_file(contract_id: str) -> Path:
    conn = get_connection()
    row = conn.execute("SELECT stored_name FROM contracts WHERE id=?", (contract_id,)).fetchone()
    conn.close()
    if row is None:
        raise ValueError(f"Contract {contract_id!r} not found.")
    path = config.CONTRACTS_DIR / row[0]
    if not path.is_file():
        raise ValueError(f"File for contract {contract_id!r} not found.")
    return path


def confirm_contract(contract_id: str, values: dict, confirmed_by: str) -> dict:
    """Record the values a person checked. From here on they take effect."""
    if not confirmed_by.strip():
        raise ValueError("The reviewer's name is required.")
    record = get_contract(contract_id)

    conn = get_connection()
    conn.execute(
        # nosec B608: column names come from the fixed _FIELDS tuple, values are bound
        f"UPDATE contracts SET status='confirmed', {', '.join(f'{f}=?' for f in _FIELDS)}, "  # nosec B608
        "confirmed_by=?, confirmed_at=? WHERE id=?",
        (*(values.get(f) for f in _FIELDS), confirmed_by.strip()[:100],
         datetime.now().isoformat(), contract_id),
    )
    if values.get("consent") == DENIED:
        # Stop anything already queued for this client
        conn.execute(
            "UPDATE follow_up_queue SET status='cancelled' WHERE client_id=? AND status='pending'",
            (record["client_id"],),
        )
    conn.commit()
    conn.close()
    return get_contract(contract_id)


def reject_contract(contract_id: str) -> dict:
    get_contract(contract_id)
    conn = get_connection()
    conn.execute("UPDATE contracts SET status='rejected' WHERE id=?", (contract_id,))
    conn.commit()
    conn.close()
    return get_contract(contract_id)


def upcoming_renewals(days: int = 90, today: date | None = None) -> list[dict]:
    """
    Confirmed contracts whose renewal, or the last day to give notice, falls
    within `days`. One contract per client: the most recently confirmed one.
    """
    today = today or date.today()
    horizon = today + timedelta(days=days)
    conn = get_connection()
    rows = conn.execute(
        f"{_SELECT} WHERE ct.status='confirmed' ORDER BY ct.confirmed_at DESC, ct.rowid DESC"
    ).fetchall()
    conn.close()

    def as_date(value: str | None) -> date | None:
        return date.fromisoformat(value) if value else None

    seen: set[str] = set()
    upcoming = []
    for row in rows:
        if row["client_id"] in seen:
            continue
        renewal = next_renewal(
            as_date(row["effective_date"]), as_date(row["renewal_date"]), row["term_months"],
            None if row["auto_renews"] is None else bool(row["auto_renews"]), today,
        )
        if renewal is None:
            continue
        seen.add(row["client_id"])
        deadline = notice_deadline(renewal, row["notice_days"])
        if renewal < today or min(d for d in (renewal, deadline) if d) > horizon:
            continue
        upcoming.append({
            "contract_id":     row["id"],
            "client_id":       row["client_id"],
            "client_name":     row["client_name"],
            "renewal_date":    renewal.isoformat(),
            "notice_deadline": deadline.isoformat() if deadline else None,
            "notice_passed":   bool(deadline and deadline < today),
            "days_to_renewal": (renewal - today).days,
            "auto_renews":     None if row["auto_renews"] is None else bool(row["auto_renews"]),
        })
    return sorted(upcoming, key=lambda r: r["notice_deadline"] or r["renewal_date"])

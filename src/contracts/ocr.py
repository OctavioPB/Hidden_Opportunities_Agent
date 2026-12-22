"""
Calls the `tomd` converter (Markdown Conversor) as a separate process.

The two projects keep separate environments: tomd needs Python 3.12 and a newer
Pillow than this application can install. TOMD_PYTHON points at the interpreter
of tomd's environment. Everything runs locally; no document leaves the machine.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404
from pathlib import Path

import config

BRIDGE = Path(__file__).with_name("bridge.py")

# Diagnostics that mean "do not trust the text without looking at the scan"
_QUALITY_WARNINGS = {
    "pdf.ocr_low_confidence": "OCR confidence is low on at least one page.",
    "pdf.low_confidence": "Parts of the layout were read with low confidence.",
    "pdf.ocr_unavailable": "A page needed OCR but Tesseract or its language data is missing.",
    "pdf.no_text_layer": "A page is an image whose text could not be read.",
    "pdf.page_unreadable": "A page could not be opened.",
    "pdf.garbage_text": "A page contains unreadable characters.",
}


class OcrError(RuntimeError):
    """The converter is not configured or failed to read the file."""


def unavailable_reason() -> str | None:
    """None when OCR can run, otherwise what the operator has to fix."""
    if not config.TOMD_PYTHON:
        return "TOMD_PYTHON is not set. Point it at the Python of the Markdown Conversor environment."
    if not Path(config.TOMD_PYTHON).is_file():
        return f"TOMD_PYTHON does not exist: {config.TOMD_PYTHON}"
    return None


def convert_pdf(path: Path, mode: str = "auto") -> dict:
    """Return {"markdown": str, "diagnostics": list} for one PDF."""
    reason = unavailable_reason()
    if reason:
        raise OcrError(reason)

    # The converter needs no credentials of ours
    env = {k: v for k, v in os.environ.items() if not k.endswith(("_API_KEY", "_SECRET_KEY", "_TOKEN"))}
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(  # nosec B603: fixed argument list, interpreter path from configuration
            [config.TOMD_PYTHON, "-P", str(BRIDGE), str(path), mode],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=config.TOMD_TIMEOUT_SECONDS,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise OcrError(f"Conversion exceeded {config.TOMD_TIMEOUT_SECONDS}s.") from exc
    except OSError as exc:
        raise OcrError(f"Could not start the converter: {exc}") from exc

    if proc.returncode != 0:
        last = (proc.stderr.strip().splitlines() or ["no error output"])[-1]
        raise OcrError(f"Converter failed: {last[:300]}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise OcrError("Converter returned unreadable output.") from exc


def quality_warnings(diagnostics: list[dict]) -> list[str]:
    """Human-readable warnings for the reviewer, one per problem type."""
    codes = {d.get("code") for d in diagnostics}
    return [text for code, text in _QUALITY_WARNINGS.items() if code in codes]

"""
Outbound webhooks (Slack). One place that checks the URL and never lets a delivery
failure surface in a request whose database changes are already committed.
"""

from __future__ import annotations

import logging

import httpx

import config

logger = logging.getLogger(__name__)


def post_json(payload: dict, url: str | None = None, timeout: float = 5.0) -> bool:
    """POST `payload` to the Slack webhook. True when delivered."""
    url = url if url is not None else config.SLACK_WEBHOOK_URL
    if not url:
        logger.warning("SLACK_WEBHOOK_URL is not set; message not delivered.")
        return False
    if not url.startswith("https://"):
        # Slack webhooks are https. Refusing anything else keeps file:// and
        # plain-http URLs from a bad configuration out of the request.
        logger.error("Refusing to post to a non-https webhook URL.")
        return False
    try:
        response = httpx.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("Webhook delivery failed: %s", exc)
        return False
    return True

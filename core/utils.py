"""Shared formatting, CSV sanitization, and audit logging helpers."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.utils.text import slugify

CURRENCY_SYMBOLS = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "INR": "₹",
    "CAD": "CA$",
    "AUD": "A$",
}


def format_money(amount: Decimal | None, currency: str = "USD") -> str:
    """Format a Decimal monetary amount safely with currency symbol."""
    if amount is None:
        return "—"
    symbol = CURRENCY_SYMBOLS.get(currency, f"{currency} ")
    return f"{symbol}{amount:,.2f}"


def sanitize_csv_cell(value: Any) -> str:
    """
    Prevent spreadsheet formula injection in CSV exports.
    Prefixes potentially executable leading characters with a single quote.
    """
    if value is None:
        return ""
    text = str(value).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    if text and text[0] in ("=", "+", "-", "@", "\t"):
        return f"'{text}"
    return text


def safe_download_filename(name: str, fallback: str = "export", ext: str = "txt") -> str:
    """Create a safe ASCII filename for Content-Disposition headers."""
    cleaned = slugify(name) or fallback
    return f"{cleaned[:60]}.{ext}"


def record_audit_log(
    workspace,
    actor,
    action: str,
    summary: str,
    target_type: str = "",
    target_id: Any = "",
) -> None:
    """Write a non-PII audit log entry for important workspace events."""
    from core.models import AuditLog

    if workspace is None:
        return
    AuditLog.objects.create(
        workspace=workspace,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action[:80],
        target_type=target_type[:64],
        target_id=str(target_id)[:64] if target_id else "",
        summary=summary[:255],
    )

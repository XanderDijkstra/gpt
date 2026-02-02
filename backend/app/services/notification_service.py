"""Notification service for sending high-confidence tender alerts via Slack and Email."""

import logging
from typing import Optional

import httpx

from app.core.config import settings
from app.models.tender import Tender

logger = logging.getLogger(__name__)


def _build_tender_summary(tender: Tender) -> str:
    """Build a human-readable summary of a tender for notifications."""
    deadline_str = tender.deadline.strftime("%Y-%m-%d %H:%M") if tender.deadline else "N/A"
    value_str = f"{tender.estimated_value:,.0f} {tender.currency}" if tender.estimated_value else "Not disclosed"

    lines = [
        f"*{tender.title}*",
        f"Buyer: {tender.buyer_name}",
        f"Deadline: {deadline_str}",
        f"Estimated Value: {value_str}",
        f"Win Probability: {tender.win_probability}/100",
        f"Verdict: {tender.verdict.value.upper() if tender.verdict else 'N/A'}",
    ]

    if tender.strategy_angle:
        lines.append(f"Strategy: {tender.strategy_angle[:200]}")

    return "\n".join(lines)


async def send_slack_notification(tenders: list[Tender]) -> bool:
    """Send a summary of high-confidence tenders to Slack."""
    webhook_url = settings.slack_webhook_url
    if not webhook_url:
        logger.info("Slack webhook not configured, skipping notification")
        return False

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"Doffin Scout: {len(tenders)} New High-Confidence Tender(s)",
            },
        }
    ]

    for tender in tenders[:10]:  # Limit to 10 per message
        summary = _build_tender_summary(tender)
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": summary},
        })
        blocks.append({"type": "divider"})

    payload = {"blocks": blocks}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(webhook_url, json=payload)
            if resp.status_code == 200:
                logger.info("Slack notification sent for %d tenders", len(tenders))
                return True
            logger.warning("Slack webhook returned %d: %s", resp.status_code, resp.text[:200])
    except httpx.HTTPError as exc:
        logger.error("Slack notification failed: %s", exc)

    return False


async def send_email_notification(tenders: list[Tender]) -> bool:
    """Send a summary of high-confidence tenders via email."""
    if not all([settings.smtp_host, settings.smtp_user, settings.notification_email_to]):
        logger.info("Email not configured, skipping notification")
        return False

    try:
        import aiosmtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"Doffin Scout: {len(tenders)} New Tender Alert(s)"
        msg["From"] = settings.smtp_user
        msg["To"] = settings.notification_email_to

        # Build HTML body
        html_parts = [
            "<html><body>",
            f"<h2>Doffin Scout — {len(tenders)} High-Confidence Tender(s)</h2>",
        ]
        for tender in tenders[:10]:
            deadline_str = tender.deadline.strftime("%Y-%m-%d") if tender.deadline else "N/A"
            value_str = (
                f"{tender.estimated_value:,.0f} {tender.currency}"
                if tender.estimated_value else "N/A"
            )
            html_parts.append(f"""
            <div style="border:1px solid #ddd; padding:12px; margin:8px 0; border-radius:6px;">
                <h3>{tender.title}</h3>
                <p><strong>Buyer:</strong> {tender.buyer_name}</p>
                <p><strong>Deadline:</strong> {deadline_str}</p>
                <p><strong>Value:</strong> {value_str}</p>
                <p><strong>Win Probability:</strong> {tender.win_probability}/100</p>
                <p><strong>Verdict:</strong> {tender.verdict.value.upper() if tender.verdict else 'N/A'}</p>
                <p><em>{tender.strategy_angle[:200] if tender.strategy_angle else ''}</em></p>
            </div>
            """)
        html_parts.append("</body></html>")

        # Plain text fallback
        text_parts = [_build_tender_summary(t) for t in tenders[:10]]

        msg.attach(MIMEText("\n\n---\n\n".join(text_parts), "plain"))
        msg.attach(MIMEText("\n".join(html_parts), "html"))

        await aiosmtplib.send(
            msg,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user,
            password=settings.smtp_password,
            use_tls=True,
        )
        logger.info("Email notification sent for %d tenders", len(tenders))
        return True

    except Exception as exc:
        logger.error("Email notification failed: %s", exc)
        return False


async def notify_high_confidence(tenders: list[Tender]) -> dict:
    """Send notifications for high-confidence tenders via all configured channels."""
    results = {"slack": False, "email": False, "count": len(tenders)}

    if not tenders:
        return results

    results["slack"] = await send_slack_notification(tenders)
    results["email"] = await send_email_notification(tenders)

    return results

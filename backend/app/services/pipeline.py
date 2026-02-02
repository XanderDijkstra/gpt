"""Tender processing pipeline.

Orchestrates: Fetch → Parse → Analyze → Store → Notify
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session
from app.models.tender import Tender, TenderVerdict
from app.parsers.eforms_parser import ParsedNotice, parse_eforms_xml, parse_json_notice
from app.services.analyst_engine import (
    calculate_win_probability,
    determine_verdict,
    run_kill_check,
    run_risk_detection,
    run_scoring_matrix,
)
from app.services.doffin_client import doffin_client
from app.services.llm_service import (
    format_kill_check_summary,
    format_risk_summary,
    format_scoring_summary,
    generate_analysis,
)
from app.services.notification_service import notify_high_confidence

logger = logging.getLogger(__name__)


async def run_pipeline() -> dict:
    """Execute the full tender processing pipeline.

    Returns a summary dict with counts of processed/new/notified tenders.
    """
    logger.info("Starting tender pipeline run")
    stats = {
        "fetched": 0,
        "new": 0,
        "analyzed": 0,
        "high_confidence": 0,
        "notified": 0,
        "errors": 0,
    }

    # Step 1: Fetch notices from Doffin
    notices_data = await _fetch_notices()
    stats["fetched"] = len(notices_data)
    logger.info("Fetched %d notices from Doffin", len(notices_data))

    if not notices_data:
        return stats

    # Step 2: Parse, analyze, and store each notice
    high_confidence_tenders = []

    async with async_session() as session:
        for notice_data in notices_data:
            try:
                tender = await _process_single_notice(notice_data, session)
                if tender is None:
                    continue

                stats["new"] += 1

                # Run analysis
                await _analyze_tender(tender, session)
                stats["analyzed"] += 1

                # Track high-confidence results
                if tender.win_probability and tender.win_probability >= 55:
                    high_confidence_tenders.append(tender)
                    stats["high_confidence"] += 1

            except Exception as exc:
                logger.error("Error processing notice: %s", exc)
                stats["errors"] += 1

        await session.commit()

    # Step 3: Send notifications for high-confidence matches
    if high_confidence_tenders:
        notif_result = await notify_high_confidence(high_confidence_tenders)
        stats["notified"] = notif_result["count"]

        # Mark as notified
        async with async_session() as session:
            for tender in high_confidence_tenders:
                tender.notified = True
            session.add_all(high_confidence_tenders)
            await session.commit()

    logger.info(
        "Pipeline complete: %d fetched, %d new, %d analyzed, %d high-confidence",
        stats["fetched"], stats["new"], stats["analyzed"], stats["high_confidence"],
    )
    return stats


async def _fetch_notices() -> list[dict]:
    """Fetch recent notices matching our CPV codes."""
    # Look back 7 days to catch anything we might have missed
    published_from = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")

    all_notices = []
    page = 1
    max_pages = 5  # Safety limit

    while page <= max_pages:
        result = await doffin_client.search_notices(
            published_from=published_from,
            page=page,
            page_size=50,
        )

        notices = result.get("notices", result.get("results", []))
        if not notices:
            break

        all_notices.extend(notices)

        total = result.get("total", result.get("totalCount", len(notices)))
        if len(all_notices) >= total:
            break
        page += 1

    return all_notices


async def _process_single_notice(
    notice_data: dict, session: AsyncSession
) -> Optional[Tender]:
    """Parse a notice and store it if new. Returns None if already exists."""
    # Parse from JSON first
    parsed = parse_json_notice(notice_data)
    if not parsed.notice_id:
        return None

    # Check if we already have this notice
    existing = await session.execute(
        select(Tender).where(Tender.id == parsed.notice_id)
    )
    if existing.scalar_one_or_none() is not None:
        return None

    # Try to get the full XML for richer parsing
    xml_content = await doffin_client.get_notice_xml(parsed.notice_id)
    if xml_content:
        xml_parsed = parse_eforms_xml(xml_content)
        if xml_parsed:
            # Merge XML data into JSON-parsed data (XML is more detailed)
            parsed = _merge_parsed(parsed, xml_parsed)

    # Create database record
    tender = Tender(
        id=parsed.notice_id,
        title=parsed.title or "Untitled",
        description=parsed.description,
        buyer_name=parsed.buyer_name,
        buyer_org_id=parsed.buyer_org_id,
        publication_date=parsed.publication_date,
        deadline=parsed.deadline,
        estimated_value=parsed.estimated_value,
        currency=parsed.currency,
        cpv_codes=parsed.cpv_codes,
        procedure_type=parsed.procedure_type,
        notice_type=parsed.notice_type,
        nuts_codes=parsed.nuts_codes,
        location_text=parsed.location_text,
        qualification_requirements=parsed.qualification_requirements,
        min_revenue_requirement=parsed.min_revenue_requirement,
        required_certifications=parsed.required_certifications,
        in_house_requirement=parsed.in_house_requirement,
        award_criteria=parsed.award_criteria,
        raw_xml=parsed.raw_xml,
    )

    session.add(tender)
    return tender


def _merge_parsed(json_parsed: ParsedNotice, xml_parsed: ParsedNotice) -> ParsedNotice:
    """Merge XML-parsed data into JSON-parsed, preferring XML where available."""
    result = xml_parsed

    # Use JSON values as fallback for fields XML didn't populate
    if not result.title and json_parsed.title:
        result.title = json_parsed.title
    if not result.description and json_parsed.description:
        result.description = json_parsed.description
    if not result.buyer_name and json_parsed.buyer_name:
        result.buyer_name = json_parsed.buyer_name
    if not result.buyer_org_id and json_parsed.buyer_org_id:
        result.buyer_org_id = json_parsed.buyer_org_id
    if result.publication_date is None and json_parsed.publication_date:
        result.publication_date = json_parsed.publication_date
    if result.deadline is None and json_parsed.deadline:
        result.deadline = json_parsed.deadline
    if result.estimated_value is None and json_parsed.estimated_value:
        result.estimated_value = json_parsed.estimated_value
    if not result.cpv_codes and json_parsed.cpv_codes:
        result.cpv_codes = json_parsed.cpv_codes
    if not result.notice_type and json_parsed.notice_type:
        result.notice_type = json_parsed.notice_type

    # Combine full text
    if json_parsed.full_text and result.full_text:
        result.full_text = result.full_text + "\n\n---\n\n" + json_parsed.full_text
    elif json_parsed.full_text:
        result.full_text = json_parsed.full_text

    return result


async def _analyze_tender(tender: Tender, session: AsyncSession):
    """Run the three-phase analysis on a tender and update the record."""
    # Build a ParsedNotice-like object from the stored tender
    notice = ParsedNotice()
    notice.notice_id = tender.id
    notice.title = tender.title
    notice.description = tender.description
    notice.full_text = tender.raw_xml or tender.description or ""
    notice.min_revenue_requirement = tender.min_revenue_requirement
    notice.required_certifications = tender.required_certifications or []
    notice.in_house_requirement = tender.in_house_requirement
    notice.location_text = tender.location_text
    notice.award_criteria = tender.award_criteria or []
    notice.price_weight = tender.price_weight
    notice.quality_weight = tender.quality_weight
    notice.environment_weight = tender.environment_weight
    notice.qualification_requirements = tender.qualification_requirements or {}

    # Phase A: Kill-Check
    kill_check = run_kill_check(notice)
    tender.kill_check_passed = kill_check.passed
    tender.kill_check_reasons = kill_check.reasons

    # Phase B: Scoring Matrix
    scoring = run_scoring_matrix(notice)
    tender.price_weight = scoring.price_weight
    tender.quality_weight = scoring.quality_weight
    tender.environment_weight = scoring.environment_weight
    tender.green_rule_compliant = scoring.green_rule_compliant
    if scoring.criteria:
        tender.award_criteria = [
            {"name": c.name, "weight": c.weight, "description": c.description}
            for c in scoring.criteria
        ]

    # Phase C: Risk Detection
    risk = run_risk_detection(notice)
    tender.poison_pills = [
        {"description": p.description, "severity": p.severity, "detail": p.detail}
        for p in risk.poison_pills
    ]
    tender.golden_nuggets = [
        {"description": g.description, "advantage_type": g.advantage_type, "detail": g.detail}
        for g in risk.golden_nuggets
    ]

    # Calculate win probability
    tender.win_probability = calculate_win_probability(kill_check, scoring, risk)
    tender.verdict = TenderVerdict(determine_verdict(tender.win_probability, kill_check))

    # LLM strategic analysis
    llm_result = await generate_analysis(
        title=tender.title,
        description=tender.description,
        full_text=notice.full_text[:8000],
        kill_check_summary=format_kill_check_summary(kill_check),
        scoring_summary=format_scoring_summary(scoring),
        risk_summary=format_risk_summary(risk),
    )

    if llm_result:
        # LLM verdict can override if kill-check passed
        if kill_check.passed and llm_result.get("verdict"):
            llm_verdict = llm_result["verdict"]
            if llm_verdict in ("bid", "no-bid"):
                tender.verdict = TenderVerdict(llm_verdict)
        tender.strategy_angle = llm_result.get("strategy_angle", "")
        tender.qa_questions = llm_result.get("qa_questions", [])
        tender.full_analysis = llm_result.get("full_analysis", "")

    tender.analyzed = True


async def reanalyze_tender(tender_id: str) -> Optional[Tender]:
    """Re-run analysis on a single tender by ID."""
    async with async_session() as session:
        result = await session.execute(
            select(Tender).where(Tender.id == tender_id)
        )
        tender = result.scalar_one_or_none()
        if tender is None:
            return None

        tender.analyzed = False
        await _analyze_tender(tender, session)
        await session.commit()
        return tender

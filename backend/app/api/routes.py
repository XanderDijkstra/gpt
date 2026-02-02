"""API routes for the Doffin Scout dashboard."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.tender import Tender
from app.schemas.tender import (
    PollStatusResponse,
    TenderDetail,
    TenderListResponse,
    TenderSummary,
)
from app.services.pipeline import reanalyze_tender, run_pipeline
from app.services.scheduler import get_scheduler_status

router = APIRouter(prefix="/api", tags=["tenders"])


@router.get("/tenders", response_model=TenderListResponse)
async def list_tenders(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    verdict: Optional[str] = Query(None),
    min_probability: Optional[int] = Query(None, ge=0, le=100),
    sort_by: str = Query("created_at", regex="^(created_at|deadline|win_probability|estimated_value|title)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List tenders with filtering, sorting, and pagination."""
    query = select(Tender)

    # Filters
    if verdict:
        query = query.where(Tender.verdict == verdict)
    if min_probability is not None:
        query = query.where(Tender.win_probability >= min_probability)
    if search:
        pattern = f"%{search}%"
        query = query.where(
            Tender.title.ilike(pattern) | Tender.buyer_name.ilike(pattern)
        )

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Sort
    sort_col = getattr(Tender, sort_by, Tender.created_at)
    if sort_order == "desc":
        query = query.order_by(desc(sort_col))
    else:
        query = query.order_by(sort_col)

    # Paginate
    offset = (page - 1) * per_page
    query = query.offset(offset).limit(per_page)

    result = await db.execute(query)
    tenders = result.scalars().all()

    return TenderListResponse(
        tenders=[
            TenderSummary(
                id=t.id,
                title=t.title,
                buyer_name=t.buyer_name,
                deadline=t.deadline,
                estimated_value=t.estimated_value,
                currency=t.currency,
                win_probability=t.win_probability,
                verdict=t.verdict.value if t.verdict else None,
                cpv_codes=t.cpv_codes or [],
                analyzed=t.analyzed,
                created_at=t.created_at,
            )
            for t in tenders
        ],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/tenders/{tender_id}", response_model=TenderDetail)
async def get_tender(tender_id: str, db: AsyncSession = Depends(get_db)):
    """Get full detail for a single tender including analysis."""
    result = await db.execute(select(Tender).where(Tender.id == tender_id))
    tender = result.scalar_one_or_none()

    if tender is None:
        raise HTTPException(status_code=404, detail="Tender not found")

    return TenderDetail(
        id=tender.id,
        title=tender.title,
        description=tender.description,
        buyer_name=tender.buyer_name,
        buyer_org_id=tender.buyer_org_id,
        publication_date=tender.publication_date,
        deadline=tender.deadline,
        estimated_value=tender.estimated_value,
        currency=tender.currency,
        win_probability=tender.win_probability,
        verdict=tender.verdict.value if tender.verdict else None,
        cpv_codes=tender.cpv_codes or [],
        analyzed=tender.analyzed,
        created_at=tender.created_at,
        procedure_type=tender.procedure_type,
        notice_type=tender.notice_type,
        location_text=tender.location_text,
        nuts_codes=tender.nuts_codes or [],
        kill_check_passed=tender.kill_check_passed,
        kill_check_reasons=tender.kill_check_reasons or [],
        min_revenue_requirement=tender.min_revenue_requirement,
        required_certifications=tender.required_certifications or [],
        in_house_requirement=tender.in_house_requirement,
        award_criteria=tender.award_criteria or [],
        price_weight=tender.price_weight,
        quality_weight=tender.quality_weight,
        environment_weight=tender.environment_weight,
        green_rule_compliant=tender.green_rule_compliant,
        poison_pills=tender.poison_pills or [],
        golden_nuggets=tender.golden_nuggets or [],
        strategy_angle=tender.strategy_angle,
        qa_questions=tender.qa_questions or [],
        full_analysis=tender.full_analysis,
        source_url=tender.source_url,
        updated_at=tender.updated_at,
    )


@router.post("/tenders/{tender_id}/reanalyze")
async def reanalyze(tender_id: str):
    """Re-run analysis on a specific tender."""
    tender = await reanalyze_tender(tender_id)
    if tender is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    return {"status": "ok", "tender_id": tender.id, "win_probability": tender.win_probability}


@router.post("/poll")
async def trigger_poll():
    """Manually trigger a Doffin API poll and analysis run."""
    stats = await run_pipeline()
    return {"status": "ok", "stats": stats}


@router.get("/status", response_model=PollStatusResponse)
async def get_status(db: AsyncSession = Depends(get_db)):
    """Get system status including scheduler and tender counts."""
    sched = get_scheduler_status()

    count_result = await db.execute(select(func.count()).select_from(Tender))
    total = count_result.scalar() or 0

    return PollStatusResponse(
        last_poll=sched.get("last_run"),
        next_poll=sched.get("next_run"),
        total_tenders=total,
        new_since_last_poll=(sched.get("last_result") or {}).get("new", 0),
        status="running" if sched.get("running") else "stopped",
    )


@router.get("/stats")
async def get_stats(db: AsyncSession = Depends(get_db)):
    """Get dashboard statistics."""
    total = (await db.execute(select(func.count()).select_from(Tender))).scalar() or 0
    analyzed = (
        await db.execute(
            select(func.count()).select_from(
                select(Tender).where(Tender.analyzed == True).subquery()
            )
        )
    ).scalar() or 0
    bid_count = (
        await db.execute(
            select(func.count()).select_from(
                select(Tender).where(Tender.verdict == "bid").subquery()
            )
        )
    ).scalar() or 0
    high_prob = (
        await db.execute(
            select(func.count()).select_from(
                select(Tender).where(Tender.win_probability >= 55).subquery()
            )
        )
    ).scalar() or 0

    avg_prob = (
        await db.execute(
            select(func.avg(Tender.win_probability)).where(
                Tender.win_probability.isnot(None)
            )
        )
    ).scalar()

    return {
        "total_tenders": total,
        "analyzed": analyzed,
        "bid_recommended": bid_count,
        "high_confidence": high_prob,
        "average_win_probability": round(avg_prob, 1) if avg_prob else None,
    }

"""Coaching API routes — LLM reports, coaching history."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from ...db.postgres import get_db
from ...db.models import Match, CoachingReport, PlayerMatchStats
from ...coaching.llm import get_llm
from ...analytics.benchmarks import compare_to_benchmark
from ...analytics.positioning import generate_positioning_report

logger = logging.getLogger("neurotact.api.coaching")
router = APIRouter(prefix="/api/coaching", tags=["Coaching"])


@router.post("/{match_id}/analyze")
async def analyze_match(
    match_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Generate an LLM coaching report for a match.
    
    Uses Ollama (free, local) by default. Falls back to error
    if no LLM is available.
    """
    # Get match
    result = await db.execute(select(Match).where(Match.id == match_id))
    match = result.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    # Get player stats
    stats_result = await db.execute(
        select(PlayerMatchStats).where(PlayerMatchStats.match_id == match_id)
    )
    stats = stats_result.scalars().first()

    # Build match summary for LLM
    match_summary = {
        "map": match.map_name,
        "result": match.result,
        "score_ct": match.score_ct,
        "score_t": match.score_t,
        "total_rounds": match.total_rounds,
        "stats": {},
        "positioning": {},
        "benchmark": {},
    }

    if stats:
        match_summary["stats"] = {
            "kills": stats.kills,
            "deaths": stats.deaths,
            "assists": stats.assists,
            "adr": stats.adr,
            "kast": stats.kast,
            "headshot_pct": stats.headshot_pct,
            "rating_2": stats.rating_2,
            "first_kills": stats.first_kills,
            "first_deaths": stats.first_deaths,
            "economy_rating": stats.economy_rating,
            "utility": {
                "smokes_thrown": stats.smokes_thrown,
                "flashes_thrown": stats.flashes_thrown,
                "he_thrown": stats.he_thrown,
                "molotovs_thrown": stats.molotovs_thrown,
            },
        }

        # Add benchmark comparison
        benchmark = compare_to_benchmark(match_summary["stats"], faceit_level=5)
        match_summary["benchmark"] = benchmark

    # Get LLM
    llm = get_llm()
    if not llm.is_available():
        raise HTTPException(
            status_code=503,
            detail="No LLM available. Start Ollama: `ollama serve` then `ollama pull mistral`"
        )

    # Generate analysis
    report_text = llm.analyze_match(match_summary)

    # Store report
    report = CoachingReport(
        match_id=match_id,
        llm_provider=llm.get_model_name().split("/")[0],
        model_name=llm.get_model_name().split("/")[-1],
        report_text=report_text,
    )
    db.add(report)
    await db.flush()

    return {
        "report_id": report.id,
        "match_id": match_id,
        "model": llm.get_model_name(),
        "report": report_text,
        "benchmark": match_summary.get("benchmark", {}),
    }


@router.get("/{match_id}/reports")
async def get_coaching_reports(
    match_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get all coaching reports for a match."""
    result = await db.execute(
        select(CoachingReport)
        .where(CoachingReport.match_id == match_id)
        .order_by(desc(CoachingReport.created_at))
    )
    reports = result.scalars().all()

    return {
        "reports": [
            {
                "id": r.id,
                "model": f"{r.llm_provider}/{r.model_name}",
                "report": r.report_text,
                "top_mistakes": r.top_mistakes,
                "improvements": r.improvements,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reports
        ]
    }


@router.get("/llm/status")
async def llm_status():
    """Check LLM availability."""
    llm = get_llm()
    return {
        "provider": llm.get_model_name(),
        "available": llm.is_available(),
    }

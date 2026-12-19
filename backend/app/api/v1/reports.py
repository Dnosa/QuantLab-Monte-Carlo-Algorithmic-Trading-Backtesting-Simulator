"""Report export endpoints: download real PDF and Excel (.xlsx) reports for completed runs."""

import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.backtest import BacktestRun, BacktestStatus
from app.models.monte_carlo import MonteCarloRun, MonteCarloStatus
from app.models.prop_firm import SimulationResult
from app.models.trade import Trade
from app.models.user import User
from app.services.reports import build_excel_report, build_pdf_report

router = APIRouter()


@router.get(
    "/backtests/{run_id}",
    summary="Download a PDF or Excel (.xlsx) report for a completed backtest run",
)
async def export_backtest_report(
    run_id: uuid.UUID,
    format: str = Query("pdf", pattern="^(pdf|xlsx)$", description="Report format: pdf or xlsx"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    run = (
        await db.execute(
            select(BacktestRun).where(
                BacktestRun.id == run_id,
                BacktestRun.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest run not found")
    if run.status != BacktestStatus.COMPLETED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Backtest run is not completed")

    trades = (
        await db.execute(
            select(Trade).where(Trade.backtest_run_id == run.id).order_by(Trade.entry_time)
        )
    ).scalars().all()

    mc_run = (
        await db.execute(
            select(MonteCarloRun)
            .where(
                MonteCarloRun.backtest_run_id == run.id,
                MonteCarloRun.user_id == current_user.id,
                MonteCarloRun.status == MonteCarloStatus.COMPLETED,
            )
            .order_by(MonteCarloRun.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    # Latest prop-firm simulation referencing this backtest run (if any)
    prop_sims = (
        await db.execute(
            select(SimulationResult)
            .where(
                SimulationResult.user_id == current_user.id,
                SimulationResult.result_type == "prop_firm_challenge",
            )
            .order_by(SimulationResult.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    prop_sim = next(
        (s for s in prop_sims if (s.data or {}).get("backtest_run_id") == str(run.id)),
        None,
    )

    short_id = str(run.id)[:8]
    if format == "xlsx":
        content = build_excel_report(run, trades, mc_run=mc_run, prop_sim=prop_sim)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="quantlab_backtest_{short_id}.xlsx"'},
        )

    content = build_pdf_report(run, trades, mc_run=mc_run, prop_sim=prop_sim)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="quantlab_backtest_{short_id}.pdf"'},
    )

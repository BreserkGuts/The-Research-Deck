"""FastAPI v1 REST and SSE endpoints (no business logic in routers)."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import check_database_ready, get_db, get_session_factory
from app.domain.reliability.engine import get_methodology_documentation
from app.repositories.research_repo import ResearchRepository
from app.schemas.research import (
    CreateResearchRunRequest,
    CreateResearchRunResponse,
    HealthResponse,
    MethodologyResponse,
    ReportResponse,
    RunEventResponse,
    RunListResponse,
    RunSummaryResponse,
)
from app.services.event_broker import event_broker
from app.services.research_service import ResearchService

router = APIRouter(prefix="/api/v1", tags=["research-desk"])


def get_service() -> ResearchService:
    return ResearchService()


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Liveness check."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        provider_mode=settings.research_provider_mode,
    )


@router.get("/ready", response_model=HealthResponse)
def readiness_check() -> HealthResponse:
    """Readiness check including database connectivity."""
    settings = get_settings()
    check_database_ready()
    return HealthResponse(
        status="ready",
        app_name=settings.app_name,
        provider_mode=settings.research_provider_mode,
        database="connected",
    )


@router.get("/config/status")
def get_config_status() -> dict[str, object]:
    """Return non-secret configuration flags (never API keys or tokens)."""
    return get_settings().config_status_payload()


@router.get("/methodology/reliability", response_model=MethodologyResponse)
def get_reliability_methodology() -> MethodologyResponse:
    """Return weights, formula version, and conservative scoring documentation."""
    return get_methodology_documentation()


@router.post(
    "/research-runs",
    response_model=CreateResearchRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_research_run(
    payload: CreateResearchRunRequest,
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> CreateResearchRunResponse:
    """Create a queued research run and launch asynchronous LangGraph execution."""
    created = service.create_run(db, payload)
    service.schedule_run_execution(created.id)
    return created


@router.get("/research-runs", response_model=RunListResponse)
def list_research_runs(
    ticker: str | None = Query(default=None, max_length=12),
    run_status: str | None = Query(default=None, alias="status", max_length=24),
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None),
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> RunListResponse:
    """List saved research runs with optional ticker and status filters."""
    return service.list_runs(
        db,
        ticker=ticker,
        status=run_status,
        limit=limit,
        cursor=cursor,
    )


@router.get("/research-runs/{run_id}", response_model=RunSummaryResponse)
def get_research_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> RunSummaryResponse:
    """Retrieve run metadata and current agent statuses."""
    return service.get_run_summary(db, run_id)


@router.get("/research-runs/{run_id}/report", response_model=ReportResponse)
def get_research_report(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> ReportResponse:
    """Retrieve complete or partial research report for a completed run."""
    return service.get_report(db, run_id)


@router.get("/research-runs/{run_id}/events", response_model=list[RunEventResponse])
def get_research_events(
    run_id: uuid.UUID,
    after_seq: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> list[RunEventResponse]:
    """Replay persisted run events since after_seq."""
    return service.list_events(db, run_id, after_seq=after_seq)


@router.post("/research-runs/{run_id}/cancel", response_model=RunSummaryResponse)
def cancel_research_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> RunSummaryResponse:
    """Best-effort cancellation for queued or running research runs."""
    return service.cancel_run(db, run_id)


@router.get("/research-runs/{run_id}/export.md", response_class=PlainTextResponse)
def export_research_markdown(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    service: ResearchService = Depends(get_service),
) -> PlainTextResponse:
    """Download formatted Markdown research memo with evidence links."""
    md = service.export_markdown(db, run_id)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="research-{run_id}.md"'},
    )


def _format_sse(event: dict[str, object]) -> str:
    seq = event["seq"]
    event_type = event["event_type"]
    data = json.dumps(event, default=str)
    return f"id: {seq}\nevent: {event_type}\ndata: {data}\n\n"


@router.get("/research-runs/{run_id}/stream")
async def stream_research_events(
    run_id: uuid.UUID,
    request: Request,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    after_seq: int = Query(default=0, ge=0),
) -> StreamingResponse:
    """Stream run progress over Server-Sent Events with Last-Event-ID replay."""
    repo = ResearchRepository()
    session_factory = get_session_factory()

    # Validate run exists before opening stream
    with session_factory() as db:
        repo.get_run(db, run_id)

    resume_seq = after_seq
    if last_event_id:
        try:
            resume_seq = max(resume_seq, int(last_event_id))
        except ValueError:
            pass

    async def event_generator() -> AsyncGenerator[str, None]:
        sent_seq = resume_seq
        async with event_broker.subscribe(run_id) as queue:
            # 1. Replay any persisted events missed before subscription
            with session_factory() as db:
                backlog = repo.list_events(db, run_id, after_seq=sent_seq)
                run = repo.get_run(db, run_id)
                is_terminal = run.status in {"completed", "failed"}

            for ev in backlog:
                payload = RunEventResponse(
                    id=ev.id,
                    seq=ev.seq,
                    run_id=ev.run_id,
                    event_type=ev.event_type,
                    status=ev.status,
                    message=ev.message,
                    agent_type=ev.agent_type,  # type: ignore[arg-type]
                    payload=ev.payload_json or {},
                    created_at=ev.created_at,
                ).model_dump(mode="json")
                sent_seq = max(sent_seq, ev.seq)
                yield _format_sse(payload)
                if ev.event_type in {"run.completed", "run.failed"}:
                    return

            if is_terminal:
                return

            # 2. Stream live events with 15-second heartbeat
            while True:
                if await request.is_disconnected():
                    break
                try:
                    live_event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    ev_seq = int(live_event.get("seq", 0))
                    if ev_seq <= sent_seq:
                        continue
                    sent_seq = ev_seq
                    yield _format_sse(live_event)
                    if live_event.get("event_type") in {"run.completed", "run.failed"}:
                        break
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    with session_factory() as db:
                        run_check = repo.get_run(db, run_id)
                        if run_check.status in {"completed", "failed"}:
                            break

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

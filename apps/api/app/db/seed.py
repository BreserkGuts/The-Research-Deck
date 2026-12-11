"""Deterministic demo seed script (python -m app.db.seed)."""

import asyncio

from app.db.base import Base
from app.db.session import get_engine, get_session_factory
from app.repositories.research_repo import ResearchRepository
from app.schemas.research import CreateResearchRunRequest
from app.services.research_service import ResearchService


async def seed_demo_runs() -> None:
    """Seed deterministic DEMO and AAPL fixture runs if database is empty."""
    Base.metadata.create_all(bind=get_engine())
    session_factory = get_session_factory()
    repo = ResearchRepository()
    service = ResearchService(repo=repo)

    with session_factory() as db:
        _, total = repo.list_runs(db, limit=1)
        if total > 0:
            print(f"Database already contains {total} research run(s); skipping seed.")
            return

        samples = [
            CreateResearchRunRequest(
                ticker="DEMO",
                mode="deep",
                research_question=(
                    "What are the primary revenue drivers, margin pressures, and macro risks "
                    "for DEMO Holdings over the next 12 months?"
                ),
            ),
            CreateResearchRunRequest(
                ticker="AAPL",
                mode="quick",
                research_question=(
                    "How do illustrative services margins and macro interest rates interact "
                    "with AAPL valuation expectations?"
                ),
            ),
        ]

        created_ids = []
        for req in samples:
            created = service.create_run(db, req)
            created_ids.append(created.id)

    for run_id in created_ids:
        await service.execute_run(run_id)
        print(f"Seeded DEMO DATA research run: {run_id}")


if __name__ == "__main__":
    asyncio.run(seed_demo_runs())

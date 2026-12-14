"""Tests for evidence validation, deduplication, and mock/live provider adapters."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import Settings
from app.core.errors import ProviderNotConfiguredError, UnsupportedTickerError
from app.domain.evidence.validator import validate_and_normalize_evidence
from app.providers.factory import build_providers
from app.providers.mock import MockMacroProvider, MockMarketDataProvider, MockNewsProvider
from app.schemas.research import AgentFindingInput, RawEvidenceItem, SpecialistOutput


def test_evidence_validation_deduplicates_and_rejects_malformed() -> None:
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    output = SpecialistOutput(
        agent="news",
        status="completed",
        summary="News summary",
        findings=[
            AgentFindingInput(
                heading="Product launch",
                body="Product launch announced",
                claim_type="fact",
                evidence_refs=["dup-secondary", "bad-url"],
            )
        ],
        raw_evidence=[
            RawEvidenceItem(
                local_id="bad-url",
                url="not-a-valid-url",
                title="Bad URL item",
                publisher="Broken",
                source_type="news_article",
                published_at=now - timedelta(days=1),
                retrieved_at=now,
            ),
            RawEvidenceItem(
                local_id="dup-secondary",
                url="https://aggregator.test/story",
                title="Company launches product",
                publisher="Aggregator",
                source_type="news_article",
                published_at=now - timedelta(days=1),
                retrieved_at=now,
                credibility_tier="secondary",
                origin_key="origin-launch-1",
            ),
            RawEvidenceItem(
                local_id="dup-primary",
                url="https://sec.test/release",
                title="Company launches product",
                publisher="Official Wire",
                source_type="press_release",
                published_at=now - timedelta(days=1),
                retrieved_at=now,
                credibility_tier="primary",
                origin_key="origin-launch-1",
            ),
            RawEvidenceItem(
                local_id="stale-item",
                url="https://old.test/article",
                title="Very old news",
                publisher="Archive",
                source_type="news_article",
                published_at=now - timedelta(days=60),
                retrieved_at=now,
                credibility_tier="reputable_secondary",
                origin_key="old-article",
            ),
        ],
    )

    result = validate_and_normalize_evidence([output], reference_time=now)
    assert result.rejected_records == 1
    assert result.duplicates_removed == 1
    assert len(result.evidence) == 2

    canonical = next(e for e in result.evidence if e.origin_key == "origin-launch-1")
    assert canonical.credibility_tier == "primary"
    assert canonical.publisher == "Official Wire"

    stale = next(e for e in result.evidence if e.origin_key == "old-article")
    assert stale.is_stale is True

    # Finding referenced dup-secondary, which should resolve to canonical evidence ID
    assert result.claims[0].evidence_ids == [canonical.id]


@pytest.mark.asyncio
async def test_mock_providers_run_offline_and_reject_non_us_tickers() -> None:
    market = MockMarketDataProvider()
    news = MockNewsProvider()
    macro = MockMacroProvider()

    company = await market.resolve_company("DEMO")
    assert company.symbol == "DEMO"
    assert company.is_demo is True

    mkt_out = await market.fetch_market_intelligence(company, "Risks?", "deep")
    news_out = await news.fetch_news_sentiment(company, "Risks?", "deep")
    macro_out = await macro.fetch_macro_context(company, "Risks?", "deep")
    assert mkt_out.status == "completed"
    assert news_out.status == "completed"
    assert macro_out.status == "completed"
    assert all(
        ev.is_demo for ev in mkt_out.raw_evidence + news_out.raw_evidence + macro_out.raw_evidence
    )

    with pytest.raises(UnsupportedTickerError):
        await market.resolve_company("RELIANCE.NS")


@pytest.mark.asyncio
async def test_live_providers_fail_closed_without_keys() -> None:
    settings = Settings(
        research_provider_mode="live",
        gemini_api_key="",
        market_data_api_key="",
        news_api_key="",
        macro_data_api_key="",
    )
    bundle = build_providers(settings)
    with pytest.raises(ProviderNotConfiguredError):
        await bundle.market.resolve_company("AAPL")


def test_settings_normalize_render_postgres_url_and_empty_gemini_model() -> None:
    s1 = Settings(database_url="postgres://user:pass@host:5432/dbname", gemini_model="")
    assert s1.database_url == "postgresql+psycopg://user:pass@host:5432/dbname"
    assert s1.gemini_model == "gemini-2.5-flash"

    s2 = Settings(database_url="postgresql://user:pass@host:5432/dbname")
    assert s2.database_url == "postgresql+psycopg://user:pass@host:5432/dbname"

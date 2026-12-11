"""Unit tests for the deterministic reliability scoring engine."""

import uuid
from datetime import UTC, datetime, timedelta

from app.domain.reliability.engine import (
    FORMULA_VERSION,
    calculate_reliability,
    load_reliability_weights,
    score_cross_source_agreement,
    score_data_completeness,
    score_data_freshness,
    score_evidence_completeness,
    score_source_credibility,
)
from app.schemas.research import (
    ClaimEvidenceLink,
    ClaimItem,
    MetricItem,
    SpecialistOutput,
    ValidatedEvidenceItem,
)

REF_NOW = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)


def _ev(
    *,
    tier: str = "primary",
    source_type: str = "sec_filing",
    days_old: int | None = 5,
    origin_key: str | None = None,
) -> ValidatedEvidenceItem:
    pub = REF_NOW - timedelta(days=days_old) if days_old is not None else None
    return ValidatedEvidenceItem(
        id=uuid.uuid4(),
        local_id="ev-1",
        url="https://example.test/doc",
        title="DEMO DATA Source",
        publisher="DEMO Publisher",
        source_type=source_type,
        published_at=pub,
        retrieved_at=REF_NOW,
        credibility_tier=tier,  # type: ignore[arg-type]
        content_hash="abc",
        origin_key=origin_key or str(uuid.uuid4()),
        is_demo=True,
        is_stale=False,
    )


def test_weights_sum_to_one() -> None:
    weights = load_reliability_weights()
    assert abs(sum(weights.values()) - 1.0) < 1e-9
    assert weights["source_credibility"] == 0.30
    assert weights["freshness"] == 0.20
    assert weights["evidence_completeness"] == 0.20
    assert weights["cross_source_agreement"] == 0.15
    assert weights["data_completeness"] == 0.15


def test_missing_publication_date_is_penalized_conservatively() -> None:
    dated = [_ev(days_old=2, source_type="news_article")]
    undated = [_ev(days_old=None, source_type="news_article")]

    fresh_dated, _ = score_data_freshness(dated, REF_NOW)
    fresh_undated, _ = score_data_freshness(undated, REF_NOW)
    assert fresh_dated > 80
    assert fresh_undated == 40

    cred_dated, _ = score_source_credibility(dated)
    cred_undated, _ = score_source_credibility(undated)
    assert cred_dated > cred_undated


def test_syndicated_duplicate_origin_does_not_inflate_agreement() -> None:
    single_origin = [
        _ev(origin_key="wire-1"),
        _ev(origin_key="wire-1"),
        _ev(origin_key="wire-1"),
    ]
    three_origins = [
        _ev(origin_key="wire-1"),
        _ev(origin_key="sec-1"),
        _ev(origin_key="macro-1"),
    ]
    score_single, _ = score_cross_source_agreement(single_origin, [])
    score_multi, _ = score_cross_source_agreement(three_origins, [])
    assert score_single == 50
    assert score_multi > score_single


def test_contradictions_reduce_cross_source_agreement() -> None:
    ev_a = _ev(origin_key="a")
    ev_b = _ev(origin_key="b")
    claim = ClaimItem(
        id=uuid.uuid4(),
        agent_type="news",
        text="Margin outlook is contested",
        claim_type="interpretation",
        evidence_ids=[ev_a.id, ev_b.id],
        evidence_links=[
            ClaimEvidenceLink(evidence_id=ev_a.id, relationship="supports"),
            ClaimEvidenceLink(evidence_id=ev_b.id, relationship="contradicts"),
        ],
    )
    clean_score, _ = score_cross_source_agreement([ev_a, ev_b], [])
    contested_score, _ = score_cross_source_agreement([ev_a, ev_b], [claim])
    assert contested_score < clean_score


def test_evidence_and_data_completeness() -> None:
    ev_a = _ev()
    supported = ClaimItem(
        id=uuid.uuid4(),
        agent_type="market",
        text="Supported fact",
        claim_type="fact",
        evidence_ids=[ev_a.id],
        evidence_links=[ClaimEvidenceLink(evidence_id=ev_a.id, relationship="supports")],
    )
    unsupported = ClaimItem(
        id=uuid.uuid4(),
        agent_type="market",
        text="Unsupported fact",
        claim_type="fact",
        evidence_ids=[],
        evidence_links=[],
    )
    score, _ = score_evidence_completeness([supported, unsupported])
    assert score == 50

    partial_outputs = [
        SpecialistOutput(
            agent="market",
            status="completed",
            summary="ok",
            metrics=[
                MetricItem(name="pe", label="P/E", value=25.0, unit="x", period="TTM"),
                MetricItem(name="div", label="Div", value=None, unit="%", period="TTM"),
            ],
        ),
        SpecialistOutput(agent="news", status="failed", summary="err"),
        SpecialistOutput(agent="macro", status="completed", summary="ok"),
    ]
    data_score, _ = score_data_completeness(partial_outputs)
    assert 40 < data_score < 80


def test_zero_evidence_returns_none_overall_score() -> None:
    summary = calculate_reliability(
        evidence=[],
        claims=[],
        specialist_outputs=[
            SpecialistOutput(agent="market", status="failed", summary="err"),
            SpecialistOutput(agent="news", status="failed", summary="err"),
            SpecialistOutput(agent="macro", status="failed", summary="err"),
        ],
        reference_time=REF_NOW,
    )
    assert summary.overall_score is None
    assert summary.formula_version == FORMULA_VERSION

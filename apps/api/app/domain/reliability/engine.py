"""Deterministic reliability scoring engine (not an LLM agent)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.schemas.research import (
    ClaimItem,
    CredibilityTier,
    MethodologyDimensionInfo,
    MethodologyResponse,
    ReliabilityDimensionDetail,
    ReliabilitySummary,
    SpecialistOutput,
    ValidatedEvidenceItem,
)

FORMULA_VERSION = "1.0"

DEFAULT_WEIGHTS: dict[str, float] = {
    "source_credibility": 0.30,
    "freshness": 0.20,
    "evidence_completeness": 0.20,
    "cross_source_agreement": 0.15,
    "data_completeness": 0.15,
}

DIMENSION_META: dict[str, tuple[str, str]] = {
    "source_credibility": (
        "Source credibility",
        "Evaluates publisher tier (primary filings/official releases vs. secondary commentary) and metadata completeness.",
    ),
    "freshness": (
        "Data freshness",
        "Measures source age against each data type's freshness window; missing publication dates are penalized.",
    ),
    "evidence_completeness": (
        "Evidence completeness",
        "Share of material factual and interpretive claims backed by validated evidence citations.",
    ),
    "cross_source_agreement": (
        "Cross-source agreement",
        "Breadth of unique independent origins and consistency across sources (syndicated copies are deduplicated).",
    ),
    "data_completeness": (
        "Data completeness",
        "Completion across the three specialist research dimensions and availability of non-null key metrics.",
    ),
}

_FRESHNESS_WINDOWS_DAYS: dict[str, int] = {
    "market_data": 7,
    "news_article": 14,
    "press_release": 14,
    "industry_commentary": 21,
    "macro_release": 45,
    "sec_filing": 120,
}

_TIER_SCORES: dict[CredibilityTier, int] = {
    "primary": 95,
    "institutional": 85,
    "reputable_secondary": 75,
    "secondary": 55,
    "unknown": 30,
}


def load_reliability_weights() -> dict[str, float]:
    """Load proposed weights from contracts/reliability-weights.json if present."""
    candidate = Path(__file__).resolve().parents[5] / "contracts" / "reliability-weights.json"
    if candidate.exists():
        data = json.loads(candidate.read_text(encoding="utf-8"))
        loaded = {item["key"]: float(item["weight"]) for item in data.get("dimensions", [])}
        if set(loaded.keys()) == set(DEFAULT_WEIGHTS.keys()):
            return loaded
    return dict(DEFAULT_WEIGHTS)


def score_source_credibility(evidence: list[ValidatedEvidenceItem]) -> tuple[int, str]:
    """Score average publisher credibility tier and metadata completeness (0-100)."""
    if not evidence:
        return 0, "No validated evidence sources were available."

    scores: list[int] = []
    missing_pub_dates = 0
    for item in evidence:
        base = _TIER_SCORES.get(item.credibility_tier, 30)
        if item.published_at is not None and item.publisher.strip():
            base = min(100, base + 5)
        elif item.published_at is None:
            missing_pub_dates += 1
            base = max(0, base - 10)
        scores.append(base)

    final_score = round(sum(scores) / len(scores))
    note = f"Averaged across {len(evidence)} deduplicated source(s)"
    if missing_pub_dates:
        note += f"; {missing_pub_dates} missing publication timestamp(s) penalized"
    return max(0, min(100, final_score)), note + "."


def score_data_freshness(
    evidence: list[ValidatedEvidenceItem],
    reference_time: datetime | None = None,
) -> tuple[int, str]:
    """Score age of sources relative to each source type's freshness window (0-100)."""
    if not evidence:
        return 0, "No evidence available to evaluate freshness."

    ref = reference_time or datetime.now(UTC)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=UTC)

    item_scores: list[int] = []
    unknown_count = 0
    stale_count = 0
    for item in evidence:
        if item.published_at is None:
            unknown_count += 1
            # Conservative policy: unknown publication date cannot score above 40
            item_scores.append(40)
            continue

        pub = item.published_at
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=UTC)
        age_days = max(0.0, (ref - pub).total_seconds() / 86400.0)
        window = float(_FRESHNESS_WINDOWS_DAYS.get(item.source_type, 30))

        if age_days <= window * 0.5:
            item_scores.append(95)
        elif age_days <= window:
            item_scores.append(82)
        elif age_days <= window * 2.0:
            stale_count += 1
            item_scores.append(50)
        else:
            stale_count += 1
            item_scores.append(25)

    final_score = round(sum(item_scores) / len(item_scores))
    parts = [f"Evaluated {len(evidence)} source(s) against type-specific freshness windows"]
    if unknown_count:
        parts.append(f"{unknown_count} unknown date(s) capped conservatively")
    if stale_count:
        parts.append(f"{stale_count} stale item(s) penalized")
    return max(0, min(100, final_score)), "; ".join(parts) + "."


def score_evidence_completeness(claims: list[ClaimItem]) -> tuple[int, str]:
    """Score proportion of material claims backed by supporting evidence links (0-100)."""
    material = [c for c in claims if c.claim_type in {"fact", "interpretation"}]
    if not material:
        return 0, "No material claims were produced."

    supported = [
        c for c in material if any(link.relationship == "supports" for link in c.evidence_links)
    ]
    ratio = len(supported) / len(material)
    final_score = round(ratio * 100)
    return (
        max(0, min(100, final_score)),
        f"{len(supported)} of {len(material)} material claim(s) carry supporting evidence links.",
    )


def score_cross_source_agreement(
    evidence: list[ValidatedEvidenceItem],
    claims: list[ClaimItem],
) -> tuple[int, str]:
    """Score agreement across unique non-syndicated origins (0-100)."""
    if not evidence:
        return 0, "No evidence origins available for cross-source comparison."

    unique_origins = {item.origin_key for item in evidence}
    origin_count = len(unique_origins)
    contradiction_links = sum(
        1 for claim in claims for link in claim.evidence_links if link.relationship == "contradicts"
    )

    if origin_count == 1:
        base = 50
        note = "Single unique origin only; capped at 50 until corroborated"
    elif origin_count == 2:
        base = 78
        note = "Two independent origins"
    else:
        base = min(95, 80 + (origin_count - 2) * 5)
        note = f"{origin_count} independent origins"

    penalty = min(35, contradiction_links * 12)
    final_score = max(0, min(100, base - penalty))
    if contradiction_links:
        note += f"; {contradiction_links} flagged contradiction(s) reduced agreement"
    return final_score, note + "."


def score_data_completeness(
    specialist_outputs: list[SpecialistOutput],
) -> tuple[int, str]:
    """Score specialist branch completion and non-null metric availability (0-100)."""
    expected_agents = 3
    completed = [o for o in specialist_outputs if o.status == "completed"]
    if not completed:
        return 0, "Zero of three specialist dimensions completed."

    branch_ratio = len(completed) / expected_agents
    all_metrics = [m for o in completed for m in o.metrics]
    if all_metrics:
        populated = sum(1 for m in all_metrics if m.value is not None)
        metric_ratio = populated / len(all_metrics)
    else:
        populated = 0
        metric_ratio = 0.5  # Conservative neutral when no structured metrics are emitted

    # 70% specialist coverage + 30% metric field completeness
    final_score = round((branch_ratio * 0.70 + metric_ratio * 0.30) * 100)
    return (
        max(0, min(100, final_score)),
        f"{len(completed)}/{expected_agents} specialist dimensions completed; "
        f"{populated}/{len(all_metrics)} metric field(s) populated.",
    )


def calculate_reliability(
    evidence: list[ValidatedEvidenceItem],
    claims: list[ClaimItem],
    specialist_outputs: list[SpecialistOutput],
    reference_time: datetime | None = None,
) -> ReliabilitySummary:
    """Compute the weighted deterministic reliability summary."""
    weights = load_reliability_weights()
    calc_time = reference_time or datetime.now(UTC)
    if calc_time.tzinfo is None:
        calc_time = calc_time.replace(tzinfo=UTC)

    cred_score, cred_exp = score_source_credibility(evidence)
    fresh_score, fresh_exp = score_data_freshness(evidence, calc_time)
    ev_comp_score, ev_comp_exp = score_evidence_completeness(claims)
    agree_score, agree_exp = score_cross_source_agreement(evidence, claims)
    data_comp_score, data_comp_exp = score_data_completeness(specialist_outputs)

    raw_scores = {
        "source_credibility": (cred_score, cred_exp),
        "freshness": (fresh_score, fresh_exp),
        "evidence_completeness": (ev_comp_score, ev_comp_exp),
        "cross_source_agreement": (agree_score, agree_exp),
        "data_completeness": (data_comp_score, data_comp_exp),
    }

    dimensions = {
        key: ReliabilityDimensionDetail(
            score=score,
            weight=weights[key],
            label=DIMENSION_META[key][0],
            explanation=explanation,
        )
        for key, (score, explanation) in raw_scores.items()
    }

    completed_branches = sum(1 for o in specialist_outputs if o.status == "completed")
    if not evidence and completed_branches == 0:
        overall_score: int | None = None
    else:
        weighted = sum(dimensions[key].score * weights[key] for key in weights)
        overall_score = max(0, min(100, round(weighted)))

    return ReliabilitySummary(
        overall_score=overall_score,
        formula_version=FORMULA_VERSION,
        calculated_at=calc_time,
        dimensions=dimensions,
        inputs={
            "evidence_count": len(evidence),
            "unique_origins": len({e.origin_key for e in evidence}),
            "claim_count": len(claims),
            "completed_specialists": completed_branches,
        },
        disclaimer="Evidence reliability is not investment confidence or a prediction.",
    )


def get_methodology_documentation() -> MethodologyResponse:
    """Return inspectable reliability methodology and educational boundary."""
    weights = load_reliability_weights()
    dims = [
        MethodologyDimensionInfo(
            key=key,
            label=DIMENSION_META[key][0],
            weight=weights[key],
            description=DIMENSION_META[key][1],
        )
        for key in DEFAULT_WEIGHTS
    ]
    return MethodologyResponse(
        formula_version=FORMULA_VERSION,
        interpretation=(
            "The reliability score (0-100) measures the quality, freshness, provenance, and "
            "completeness of retrieved evidence. It is strictly separate from the research "
            "outlook and never represents investment confidence, return probability, or advice."
        ),
        dimensions=dims,
        conservative_policy=(
            "Missing publication timestamps, uncorroborated single-origin claims, null metric "
            "fields, and failed specialist branches reduce dimension scores rather than being "
            "silently treated as complete."
        ),
        educational_boundary=(
            "The Research Desk is built for students, aspiring investors, and financial learners "
            "to inspect structured evidence. It does not issue buy/sell recommendations."
        ),
    )

"""Evidence validation, freshness checks, and syndication deduplication."""

import hashlib
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from app.schemas.research import (
    AgentType,
    ClaimEvidenceLink,
    ClaimItem,
    CredibilityTier,
    FindingItem,
    RawEvidenceItem,
    SpecialistOutput,
    ValidatedEvidenceItem,
)

_TIER_RANK: dict[CredibilityTier, int] = {
    "primary": 5,
    "institutional": 4,
    "reputable_secondary": 3,
    "secondary": 2,
    "unknown": 1,
}

_FRESHNESS_WINDOWS_DAYS: dict[str, int] = {
    "market_data": 7,
    "news_article": 14,
    "press_release": 14,
    "industry_commentary": 21,
    "macro_release": 45,
    "sec_filing": 120,
}


@dataclass(slots=True)
class ValidationResult:
    """Normalized evidence, claims, findings, and validation diagnostics."""

    evidence: list[ValidatedEvidenceItem] = field(default_factory=list)
    claims: list[ClaimItem] = field(default_factory=list)
    findings: list[FindingItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duplicates_removed: int = 0
    rejected_records: int = 0


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _is_valid_http_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _compute_content_hash(title: str, snippet: str | None) -> str:
    normalized = re.sub(r"\s+", " ", f"{title} {snippet or ''}".strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _derive_origin_key(item: RawEvidenceItem) -> str:
    if item.origin_key and item.origin_key.strip():
        return item.origin_key.strip().lower()
    host = urlparse(item.url).netloc.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", item.title.lower()).strip("-")[:48]
    return f"{host}:{slug}"


def _is_evidence_stale(
    source_type: str,
    published_at: datetime | None,
    reference_time: datetime,
) -> bool:
    if published_at is None:
        return False
    window_days = _FRESHNESS_WINDOWS_DAYS.get(source_type, 30)
    return (reference_time - published_at) > timedelta(days=window_days)


def validate_and_normalize_evidence(
    specialist_outputs: list[SpecialistOutput],
    reference_time: datetime | None = None,
) -> ValidationResult:
    """Validate raw evidence, deduplicate syndicated origins, and resolve claim links."""
    ref_time = _ensure_utc(reference_time) or datetime.now(UTC)
    result = ValidationResult()

    # Map deduplication key (origin_key or content_hash) -> canonical ValidatedEvidenceItem
    by_origin: dict[str, ValidatedEvidenceItem] = {}
    by_hash: dict[str, ValidatedEvidenceItem] = {}
    local_id_map: dict[str, uuid.UUID] = {}

    for output in specialist_outputs:
        if output.status != "completed":
            continue
        for raw in output.raw_evidence:
            if not _is_valid_http_url(raw.url):
                result.rejected_records += 1
                result.warnings.append(
                    f"Rejected malformed evidence URL for '{raw.title}' from {output.agent} agent."
                )
                continue
            if not raw.title.strip() or not raw.publisher.strip():
                result.rejected_records += 1
                result.warnings.append(
                    f"Rejected incomplete evidence record '{raw.local_id}' missing title/publisher."
                )
                continue

            pub_at = _ensure_utc(raw.published_at)
            ret_at = _ensure_utc(raw.retrieved_at) or ref_time
            if pub_at is None:
                result.warnings.append(
                    f"Source '{raw.title}' is missing a publication timestamp; freshness penalized."
                )
            elif pub_at > ref_time + timedelta(days=1):
                result.rejected_records += 1
                result.warnings.append(
                    f"Rejected evidence '{raw.title}' with future publication timestamp."
                )
                continue

            content_hash = _compute_content_hash(raw.title, raw.snippet)
            origin_key = _derive_origin_key(raw)
            stale = _is_evidence_stale(raw.source_type, pub_at, ref_time)
            if stale:
                result.warnings.append(
                    f"Source '{raw.title}' exceeds freshness window for {raw.source_type}."
                )

            existing = by_origin.get(origin_key) or by_hash.get(content_hash)
            if existing is not None:
                result.duplicates_removed += 1
                # Keep higher credibility tier record metadata if incoming is stronger
                if _TIER_RANK[raw.credibility_tier] > _TIER_RANK[existing.credibility_tier]:
                    existing.url = raw.url.strip()
                    existing.title = raw.title.strip()
                    existing.publisher = raw.publisher.strip()
                    existing.credibility_tier = raw.credibility_tier
                local_id_map[raw.local_id] = existing.id
                continue

            validated = ValidatedEvidenceItem(
                id=uuid.uuid4(),
                local_id=raw.local_id,
                url=raw.url.strip(),
                title=raw.title.strip(),
                publisher=raw.publisher.strip(),
                source_type=raw.source_type.strip(),
                published_at=pub_at,
                retrieved_at=ret_at,
                credibility_tier=raw.credibility_tier,
                content_hash=content_hash,
                origin_key=origin_key,
                snippet=raw.snippet,
                is_demo=raw.is_demo,
                is_stale=stale,
                metadata=raw.metadata,
            )
            by_origin[origin_key] = validated
            by_hash[content_hash] = validated
            local_id_map[raw.local_id] = validated.id
            result.evidence.append(validated)

    # Normalize findings and build claim-evidence associations
    for output in specialist_outputs:
        if output.status != "completed":
            continue
        agent_type: AgentType = output.agent
        for finding in output.findings:
            claim_id = uuid.uuid4()
            links: list[ClaimEvidenceLink] = []
            seen_ev_ids: set[uuid.UUID] = set()

            for ref in finding.evidence_refs:
                ev_id = local_id_map.get(ref)
                if ev_id is not None and ev_id not in seen_ev_ids:
                    links.append(ClaimEvidenceLink(evidence_id=ev_id, relationship="supports"))
                    seen_ev_ids.add(ev_id)

            for ref in finding.contradicting_refs:
                ev_id = local_id_map.get(ref)
                if ev_id is not None and ev_id not in seen_ev_ids:
                    links.append(ClaimEvidenceLink(evidence_id=ev_id, relationship="contradicts"))
                    seen_ev_ids.add(ev_id)

            if finding.claim_type == "fact" and not links:
                result.warnings.append(
                    f"Factual claim '{finding.heading}' has no valid supporting evidence link."
                )

            claim = ClaimItem(
                id=claim_id,
                agent_type=agent_type,
                text=f"{finding.heading}: {finding.body}",
                claim_type=finding.claim_type,
                confidence_label=finding.confidence_label if links else "low",
                evidence_ids=[link.evidence_id for link in links],
                evidence_links=links,
            )
            result.claims.append(claim)
            result.findings.append(
                FindingItem(
                    id=uuid.uuid4(),
                    agent_type=agent_type,
                    heading=finding.heading,
                    body=finding.body,
                    importance=finding.importance,
                    claim_ids=[claim_id],
                )
            )

    if result.duplicates_removed > 0:
        result.warnings.append(
            f"Deduplicated {result.duplicates_removed} syndicated/origin-equivalent evidence record(s)."
        )

    return result

"""Pure domain logic separating observed macro indicators from inferred market regime."""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import ValidationError

from app.core.logging import redact_secrets
from app.prompts.macro import MACRO_PROMPT_VERSION
from app.schemas.research import (
    AgentFindingInput,
    CompanyContext,
    ConfidenceLabel,
    InferredMacroRegime,
    InferredMacroRegimeLLMOutput,
    MacroContextAnalysis,
    MacroDataStatus,
    MacroRegimeClassification,
    MacroRegimeInferenceSource,
    ObservedMacroIndicator,
    SpecialistOutput,
)

_REGIME_LABELS: dict[MacroRegimeClassification, str] = {
    "restrictive_moderating": "Restrictive Policy / Moderating Inflation",
    "restrictive_inflationary": "Restrictive Policy / Elevated Inflation",
    "neutral_steady": "Neutral Policy / Steady Expansion",
    "accommodative_growth": "Accommodative Policy / Supportive Growth",
    "slowdown_headwind": "Macro Slowdown / Growth Headwind",
    "mixed_uncertain": "Mixed / Transitional Macro Backdrop",
    "insufficient_evidence": "Insufficient Evidence (Regime Undetermined)",
}

_REGIME_CLAIM_CONFLATION_HINTS = (
    "regime",
    "policy stance",
    "moderating",
    "restrictive",
    "accommodative",
    "stagflation",
    "resilient enterprise spending",
    "point to ",
    "signals ",
    "backdrop suggests",
)

_INDICATOR_ALIASES: dict[str, tuple[str, ...]] = {
    "policy_rate": ("fed_funds_rate", "us_policy_rate"),
    "treasury_10y": ("us_10y_treasury",),
    "cpi": ("us_cpi_yoy", "us_core_cpi_yoy"),
    "gdp": ("us_real_gdp_growth",),
    "unemployment": ("us_unemployment_rate",),
}

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _is_finite_number(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def _lookup_metric(
    observed_map: dict[str, ObservedMacroIndicator],
    keys: tuple[str, ...],
) -> ObservedMacroIndicator | None:
    for key in keys:
        item = observed_map.get(key)
        if item is not None and _is_finite_number(item.value) and item.status != "missing":
            return item
    return None


def _compute_data_status(observed: list[ObservedMacroIndicator]) -> MacroDataStatus:
    if not observed:
        return "unavailable"
    valid_count = sum(1 for ind in observed if _is_finite_number(ind.value) and ind.status != "missing")
    if valid_count == 0:
        return "unavailable"
    if valid_count < len(observed):
        return "partial"
    return "complete"


def build_observed_indicators(
    output: SpecialistOutput,
    *,
    reference_time: datetime | None = None,
    stale_days_threshold: int = 45,
) -> tuple[list[ObservedMacroIndicator], MacroDataStatus, list[str]]:
    """Convert provider metrics and evidence into factual ObservedMacroIndicator records.

    Never fabricates missing values: ``value is None`` or non-finite numbers stay
    ``None`` with ``status="missing"``.
    """
    ref_time = _ensure_utc(reference_time) or datetime.now(UTC)
    warnings: list[str] = []

    rates_ev = next(
        (ev for ev in output.raw_evidence if "rate" in ev.local_id or "rate" in ev.title.lower()),
        output.raw_evidence[0] if output.raw_evidence else None,
    )
    macro_ev = next(
        (
            ev
            for ev in output.raw_evidence
            if any(tok in ev.local_id for tok in ("cpi", "inflation", "gdp", "macro"))
            and ev is not rates_ev
        ),
        rates_ev,
    )

    observed: list[ObservedMacroIndicator] = []
    for metric in output.metrics:
        val = metric.value if _is_finite_number(metric.value) else None
        as_of = _ensure_utc(metric.as_of)
        ev_match = rates_ev if any(k in metric.name for k in ("rate", "treasury", "fed")) else macro_ev
        geography = (
            str(ev_match.metadata.get("geography"))
            if ev_match and ev_match.metadata.get("geography")
            else "United States"
        )

        if val is None:
            status = "missing"
            warnings.append(
                f"Observed macro indicator '{metric.label}' ({metric.name}) is unavailable; preserved as null."
            )
        elif as_of is not None and (ref_time - as_of) > timedelta(days=stale_days_threshold):
            status = "stale"
            warnings.append(
                f"Observed macro indicator '{metric.label}' ({metric.name}) exceeds {stale_days_threshold}-day freshness window."
            )
        else:
            status = "observed"

        observed.append(
            ObservedMacroIndicator(
                name=metric.name,
                label=metric.label,
                value=val,
                unit=metric.unit,
                geography=geography,
                period=metric.period,
                as_of=as_of,
                status=status,
                source_ref=ev_match.local_id if ev_match else None,
                publisher=ev_match.publisher if ev_match else None,
                is_demo=metric.is_demo,
            )
        )

    data_status = _compute_data_status(observed)
    return observed, data_status, warnings


def infer_macro_regime_deterministic(
    observed: list[ObservedMacroIndicator],
    *,
    company: CompanyContext | None = None,
    min_indicators_for_regime: int = 2,
    prompt_version: str = MACRO_PROMPT_VERSION,
    inference_source: MacroRegimeInferenceSource = "deterministic_rules",
    extra_caveats: list[str] | None = None,
) -> InferredMacroRegime:
    """Infer an interpretive macro regime strictly from non-null observed indicators."""
    observed_map = {ind.name: ind for ind in observed}
    supporting = [
        ind.name for ind in observed if _is_finite_number(ind.value) and ind.status != "missing"
    ]
    missing = [
        ind.name for ind in observed if not _is_finite_number(ind.value) or ind.status == "missing"
    ]
    stale = [ind.name for ind in observed if ind.status == "stale"]
    data_status = _compute_data_status(observed)

    caveats: list[str] = [
        "Regime classification is an interpretive summary derived from observed indicators, not a direct observation or return forecast."
    ]
    if extra_caveats:
        for item in extra_caveats:
            if item not in caveats:
                caveats.append(item)
    if stale:
        caveats.append(f"Stale observed series reduce regime certainty: {', '.join(stale)}.")
    if missing:
        caveats.append(
            f"Missing indicator(s) were not interpolated or fabricated: {', '.join(missing)}."
        )

    if len(supporting) == 0:
        return InferredMacroRegime(
            classification="insufficient_evidence",
            label=_REGIME_LABELS["insufficient_evidence"],
            stance="insufficient_evidence",
            claim_type="hypothesis",
            confidence_label="low",
            summary="No observed macroeconomic indicators were available; market regime cannot be inferred.",
            rationale=(
                "Zero non-null macroeconomic observations were returned by the provider. "
                "Following conservative policy, no regime classification or synthetic values are inferred."
            ),
            supporting_indicators=[],
            missing_indicators=missing,
            caveats=caveats,
            inference_source=inference_source,
            prompt_version=prompt_version,
        )

    if len(supporting) < min_indicators_for_regime:
        obs_desc = ", ".join(
            f"{observed_map[k].label}={observed_map[k].value}{observed_map[k].unit}"
            for k in supporting
        )
        return InferredMacroRegime(
            classification="mixed_uncertain",
            label=_REGIME_LABELS["mixed_uncertain"],
            stance="mixed",
            claim_type="hypothesis",
            confidence_label="low",
            summary=(
                f"Partial macro coverage ({len(supporting)}/{len(observed)} indicators observed): "
                "regime remains tentative."
            ),
            rationale=(
                f"Only {len(supporting)} observed indicator(s) ({obs_desc}) met non-null criteria, "
                f"below the minimum threshold of {min_indicators_for_regime} needed for a higher-confidence regime call."
            ),
            supporting_indicators=supporting,
            missing_indicators=missing,
            caveats=caveats,
            inference_source=inference_source,
            prompt_version=prompt_version,
        )

    policy_rate = _lookup_metric(observed_map, _INDICATOR_ALIASES["policy_rate"])
    treasury_10y = _lookup_metric(observed_map, _INDICATOR_ALIASES["treasury_10y"])
    cpi = _lookup_metric(observed_map, _INDICATOR_ALIASES["cpi"])
    gdp = _lookup_metric(observed_map, _INDICATOR_ALIASES["gdp"])
    unemp = _lookup_metric(observed_map, _INDICATOR_ALIASES["unemployment"])

    rate_val = policy_rate.value if policy_rate else (treasury_10y.value if treasury_10y else None)
    cpi_val = cpi.value if cpi else None
    gdp_val = gdp.value if gdp else None
    unemp_val = unemp.value if unemp else None

    if gdp_val is not None and gdp_val <= 0.5 or (unemp_val is not None and unemp_val >= 5.5):
        classification: MacroRegimeClassification = "slowdown_headwind"
        stance = "mixed" if rate_val is not None and rate_val >= 3.5 else "accommodative"
    elif rate_val is not None and rate_val >= 3.75:
        stance = "restrictive"
        if cpi_val is not None and cpi_val > 3.2:
            classification = "restrictive_inflationary"
        elif cpi_val is not None and cpi_val <= 3.2 and (gdp_val is None or gdp_val > 0.5):
            classification = "restrictive_moderating"
        else:
            classification = "restrictive_moderating" if gdp_val is not None and gdp_val >= 1.5 else "mixed_uncertain"
    elif rate_val is not None and rate_val <= 2.5:
        stance = "accommodative"
        classification = "accommodative_growth" if (gdp_val is None or gdp_val >= 1.0) else "mixed_uncertain"
    elif cpi_val is not None and gdp_val is not None:
        stance = "neutral"
        classification = "neutral_steady" if (1.5 <= cpi_val <= 3.2 and gdp_val >= 1.0) else "mixed_uncertain"
    else:
        stance = "mixed"
        classification = "mixed_uncertain"

    # Conservative confidence: interpretive macro regime is capped at medium even when complete,
    # and forced to low when data is partial or stale.
    confidence: ConfidenceLabel = (
        "medium" if data_status == "complete" and not stale else "low"
    )
    claim_type = "interpretation" if data_status == "complete" and not stale else "hypothesis"

    evidence_bits: list[str] = []
    if policy_rate is not None:
        evidence_bits.append(f"{policy_rate.label} at {policy_rate.value}% ({policy_rate.period})")
    if treasury_10y is not None:
        evidence_bits.append(f"{treasury_10y.label} at {treasury_10y.value}% ({treasury_10y.period})")
    if cpi is not None:
        evidence_bits.append(f"{cpi.label} at {cpi.value}% ({cpi.period})")
    if gdp is not None:
        evidence_bits.append(f"{gdp.label} at {gdp.value}% ({gdp.period})")
    if unemp is not None:
        evidence_bits.append(f"{unemp.label} at {unemp.value}% ({unemp.period})")

    sector_clause = (
        f" For {company.symbol} ({company.sector}), discount-rate sensitivity and demand resilience "
        "should be evaluated as hypotheses rather than guaranteed outcomes."
        if company and company.sector
        else ""
    )

    label = _REGIME_LABELS[classification]
    summary = (
        f"Inferred {label} ({confidence} confidence, {len(supporting)}/{len(observed)} indicators observed)."
    )
    rationale = (
        f"Based strictly on observed indicators ({'; '.join(evidence_bits)}), "
        f"macro conditions align with a '{label}' regime.{sector_clause}"
    )

    return InferredMacroRegime(
        classification=classification,
        label=label,
        stance=stance,
        claim_type=claim_type,
        confidence_label=confidence,
        summary=summary,
        rationale=rationale,
        supporting_indicators=supporting,
        missing_indicators=missing,
        caveats=caveats,
        inference_source=inference_source,
        prompt_version=prompt_version,
    )


def validate_and_sanitize_model_regime_output(
    raw_output: str | dict[str, Any] | InferredMacroRegimeLLMOutput,
    observed: list[ObservedMacroIndicator],
    *,
    company: CompanyContext | None = None,
    min_indicators_for_regime: int = 2,
    prompt_version: str = MACRO_PROMPT_VERSION,
) -> tuple[InferredMacroRegime, list[str]]:
    """Validate untrusted LLM/provider regime output and fall back on malformed or ungrounded claims."""
    warnings: list[str] = []
    observed_valid = {
        ind.name: ind for ind in observed if _is_finite_number(ind.value) and ind.status != "missing"
    }
    missing_names = {
        ind.name for ind in observed if not _is_finite_number(ind.value) or ind.status == "missing"
    }
    stale_names = {ind.name for ind in observed if ind.status == "stale"}
    data_status = _compute_data_status(observed)

    def _fallback(reason: str) -> tuple[InferredMacroRegime, list[str]]:
        safe_reason = redact_secrets(reason)
        warnings.append(safe_reason)
        regime = infer_macro_regime_deterministic(
            observed,
            company=company,
            min_indicators_for_regime=min_indicators_for_regime,
            prompt_version=prompt_version,
            inference_source="fallback_rules",
            extra_caveats=[safe_reason],
        )
        return regime, warnings

    parsed_dict: dict[str, Any]
    if isinstance(raw_output, InferredMacroRegimeLLMOutput):
        parsed_dict = raw_output.model_dump()
    elif isinstance(raw_output, dict):
        parsed_dict = dict(raw_output)
    elif isinstance(raw_output, str):
        cleaned = _JSON_FENCE_RE.sub("", raw_output.strip())
        if not cleaned or len(cleaned) > 16_000:
            return _fallback(
                "Malformed model regime output (empty or oversized); fell back to deterministic rules."
            )
        try:
            loaded = json.loads(cleaned)
        except json.JSONDecodeError:
            return _fallback(
                "Malformed non-JSON model regime output; fell back to deterministic rules."
            )
        if not isinstance(loaded, dict):
            return _fallback(
                "Malformed model regime output (expected JSON object); fell back to deterministic rules."
            )
        parsed_dict = loaded
    else:
        return _fallback(
            "Unsupported model regime output type; fell back to deterministic rules."
        )

    # Guard against conflating observation with inference before schema validation
    raw_claim_type = str(parsed_dict.get("claim_type") or "").strip().lower()
    if raw_claim_type == "fact":
        return _fallback(
            "Rejected model regime output that labeled an inferred market regime as 'fact'; fell back to deterministic rules."
        )

    try:
        validated = InferredMacroRegimeLLMOutput.model_validate(parsed_dict)
    except ValidationError:
        return _fallback(
            "Model regime output failed schema validation; fell back to deterministic rules."
        )

    if len(validated.summary.strip()) < 10 or len(validated.rationale.strip()) < 15:
        return _fallback(
            "Model regime output lacked sufficient rationale/summary; fell back to deterministic rules."
        )

    # Anti-fabrication: supporting_indicators must only cite observed non-null indicators
    invalid_refs = [ref for ref in validated.supporting_indicators if ref not in observed_valid]
    if invalid_refs:
        return _fallback(
            f"Rejected model regime output citing ungrounded/missing indicator(s) {invalid_refs}; fell back to deterministic rules."
        )

    if len(observed_valid) == 0:
        if validated.classification != "insufficient_evidence" or validated.stance != "insufficient_evidence":
            return _fallback(
                "Rejected directional regime inferred with zero observed indicators; fell back to insufficient_evidence."
            )
    else:
        if not validated.supporting_indicators:
            return _fallback(
                "Rejected model regime output with no supporting observed indicators; fell back to deterministic rules."
            )
        if len(observed_valid) < min_indicators_for_regime and validated.classification not in {
            "mixed_uncertain",
            "insufficient_evidence",
        }:
            return _fallback(
                "Rejected high-specificity regime inferred from insufficient observed indicators; fell back to conservative partial policy."
            )

    # Ensure missing indicators are explicitly tracked and never silently omitted
    merged_missing = sorted(missing_names | set(validated.missing_indicators))
    if set(validated.missing_indicators) & set(observed_valid):
        merged_missing = sorted(missing_names)

    confidence = validated.confidence_label
    claim_type = validated.claim_type
    caveats = list(validated.caveats)
    if data_status != "complete" or stale_names:
        if confidence == "high":
            confidence = "low"
            warnings.append(
                "Downgraded model regime confidence from 'high' to 'low' due to partial or stale macro data."
            )
        elif confidence == "medium" and len(observed_valid) < min_indicators_for_regime:
            confidence = "low"
        if data_status == "partial" and claim_type == "interpretation":
            claim_type = "hypothesis"
    elif confidence == "high":
        # Even complete macro regime inference is an interpretive construct, never high-certainty fact
        confidence = "medium"
        warnings.append(
            "Adjusted model regime confidence from 'high' to 'medium' to reflect interpretive uncertainty."
        )

    if missing_names:
        gap_note = f"Missing indicator(s) excluded from regime inference: {', '.join(sorted(missing_names))}."
        if gap_note not in caveats:
            caveats.append(gap_note)

    regime = InferredMacroRegime(
        classification=validated.classification,
        label=validated.label.strip() or _REGIME_LABELS[validated.classification],
        stance=validated.stance,
        claim_type=claim_type,
        confidence_label=confidence,
        summary=redact_secrets(validated.summary.strip()),
        rationale=redact_secrets(validated.rationale.strip()),
        supporting_indicators=list(dict.fromkeys(validated.supporting_indicators)),
        missing_indicators=merged_missing,
        caveats=[redact_secrets(c) for c in caveats if c.strip()],
        inference_source="llm_structured",
        prompt_version=prompt_version,
    )
    return regime, warnings


def _format_observed_summary_lines(observed: list[ObservedMacroIndicator]) -> str:
    parts: list[str] = []
    for ind in observed:
        val_text = f"{ind.value}{ind.unit}" if ind.value is not None else "unavailable (null)"
        parts.append(f"{ind.label} [{ind.geography}, {ind.period}]: {val_text}")
    return "; ".join(parts) if parts else "No macroeconomic series were returned."


def enforce_macro_separation(
    output: SpecialistOutput,
    *,
    company: CompanyContext | None = None,
    reference_time: datetime | None = None,
    stale_days_threshold: int = 45,
    min_indicators_for_regime: int = 2,
    prompt_version: str = MACRO_PROMPT_VERSION,
) -> tuple[SpecialistOutput, list[str]]:
    """Enforce strict observed-vs-inferred separation on any macro SpecialistOutput."""
    if output.agent != "macro":
        return output, []

    if output.status != "completed":
        analysis = output.macro_analysis or MacroContextAnalysis(
            prompt_version=prompt_version,
            data_status="unavailable",
            observed_indicators=[],
            inferred_regime=None,
            separation_enforced=True,
            warnings=list(output.limitations),
        )
        return output.model_copy(update={"macro_analysis": analysis}), []

    observed, data_status, obs_warnings = build_observed_indicators(
        output,
        reference_time=reference_time,
        stale_days_threshold=stale_days_threshold,
    )
    warnings = list(obs_warnings)

    existing_analysis = output.macro_analysis
    if existing_analysis and existing_analysis.inferred_regime is not None:
        candidate = existing_analysis.inferred_regime
        if candidate.inference_source == "llm_structured":
            regime, val_warnings = validate_and_sanitize_model_regime_output(
                candidate,
                observed,
                company=company,
                min_indicators_for_regime=min_indicators_for_regime,
                prompt_version=prompt_version,
            )
            warnings.extend(val_warnings)
        else:
            # Re-verify deterministic/fallback regime against observed values so nothing is stale or ungrounded
            valid_names = {
                ind.name for ind in observed if _is_finite_number(ind.value) and ind.status != "missing"
            }
            if any(ref not in valid_names for ref in candidate.supporting_indicators) or (
                len(valid_names) == 0 and candidate.classification != "insufficient_evidence"
            ):
                warnings.append(
                    "Recomputed macro regime because pre-populated regime referenced missing/ungrounded indicators."
                )
                regime = infer_macro_regime_deterministic(
                    observed,
                    company=company,
                    min_indicators_for_regime=min_indicators_for_regime,
                    prompt_version=prompt_version,
                    inference_source="fallback_rules",
                    extra_caveats=warnings,
                )
            else:
                regime = candidate
    else:
        regime = infer_macro_regime_deterministic(
            observed,
            company=company,
            min_indicators_for_regime=min_indicators_for_regime,
            prompt_version=prompt_version,
            inference_source="deterministic_rules",
            extra_caveats=warnings,
        )

    # Sanitize findings: never allow inferred regime statements to masquerade as claim_type="fact"
    sanitized_findings: list[AgentFindingInput] = []
    has_observed_finding = False
    has_regime_finding = False

    for finding in output.findings:
        combined = f"{finding.heading} {finding.body}".lower()
        is_regime_like = any(hint in combined for hint in _REGIME_CLAIM_CONFLATION_HINTS)
        updated_finding = finding

        if finding.claim_type == "fact" and is_regime_like:
            new_type = "hypothesis" if data_status != "complete" else "interpretation"
            updated_finding = finding.model_copy(
                update={
                    "claim_type": new_type,
                    "confidence_label": regime.confidence_label,
                }
            )
            warnings.append(
                f"Downgraded finding '{finding.heading}' from 'fact' to '{new_type}' to preserve observed/inferred boundary."
            )
            has_regime_finding = True
        elif finding.claim_type == "fact":
            has_observed_finding = True
        else:
            has_regime_finding = True

        sanitized_findings.append(updated_finding)

    # Ensure both layers are explicitly represented in findings for claim/evidence traceability
    valid_evidence_refs = [ev.local_id for ev in output.raw_evidence]
    if observed and not has_observed_finding:
        sanitized_findings.insert(
            0,
            AgentFindingInput(
                heading="Observed Macroeconomic Indicators (Factual Provider Data)",
                body=_format_observed_summary_lines(observed),
                claim_type="fact",
                evidence_refs=valid_evidence_refs,
                importance="high",
                confidence_label="high" if data_status == "complete" else "medium",
            ),
        )
    if not has_regime_finding:
        sanitized_findings.append(
            AgentFindingInput(
                heading=f"Inferred Market Regime — {regime.label}",
                body=f"{regime.rationale} Caveats: {' '.join(regime.caveats[:2])}".strip(),
                claim_type=regime.claim_type,
                evidence_refs=valid_evidence_refs if regime.supporting_indicators else [],
                importance="medium",
                confidence_label=regime.confidence_label,
            )
        )

    merged_limitations = list(output.limitations)
    for item in warnings:
        if item not in merged_limitations:
            merged_limitations.append(item)

    dedup_warnings = list(dict.fromkeys(warnings))
    analysis = MacroContextAnalysis(
        prompt_version=prompt_version,
        data_status=data_status,
        observed_indicators=observed,
        inferred_regime=regime,
        separation_enforced=True,
        warnings=dedup_warnings,
    )

    updated_output = output.model_copy(
        update={
            "findings": sanitized_findings,
            "limitations": merged_limitations,
            "macro_analysis": analysis,
        }
    )
    return updated_output, dedup_warnings

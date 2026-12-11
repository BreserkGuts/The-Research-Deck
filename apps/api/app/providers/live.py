"""Live provider adapters (fail closed with actionable errors until configured)."""

from __future__ import annotations

import json
import logging

from app.core.config import Settings
from app.core.errors import ProviderNotConfiguredError
from app.schemas.research import (
    CompanyContext,
    ResearchMode,
    SpecialistOutput,
    SynthesisOutput,
)

logger = logging.getLogger(__name__)


class LiveMarketDataProvider:
    """Placeholder live market adapter; fails closed without MARKET_DATA_API_KEY."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _require_key(self) -> str:
        key = self._settings.market_data_api_key.strip()
        if not key:
            raise ProviderNotConfiguredError("market data", "MARKET_DATA_API_KEY")
        return key

    async def resolve_company(self, ticker: str) -> CompanyContext:
        self._require_key()
        raise ProviderNotConfiguredError(
            "market data (vendor adapter pending selection)",
            "MARKET_DATA_API_KEY",
        )

    async def fetch_market_intelligence(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        self._require_key()
        raise ProviderNotConfiguredError(
            "market data (vendor adapter pending selection)",
            "MARKET_DATA_API_KEY",
        )


class LiveNewsProvider:
    """Placeholder live news adapter; fails closed without NEWS_API_KEY."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _require_key(self) -> str:
        key = self._settings.news_api_key.strip()
        if not key:
            raise ProviderNotConfiguredError("news", "NEWS_API_KEY")
        return key

    async def fetch_news_sentiment(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        self._require_key()
        raise ProviderNotConfiguredError(
            "news (vendor adapter pending selection)",
            "NEWS_API_KEY",
        )


class LiveMacroProvider:
    """Placeholder live macro adapter; fails closed without MACRO_DATA_API_KEY."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _require_key(self) -> str:
        key = self._settings.macro_data_api_key.strip()
        if not key:
            raise ProviderNotConfiguredError("macroeconomic data", "MACRO_DATA_API_KEY")
        return key

    async def fetch_macro_context(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        self._require_key()
        raise ProviderNotConfiguredError(
            "macroeconomic data (vendor adapter pending selection)",
            "MACRO_DATA_API_KEY",
        )


class LiveGeminiLLMProvider:
    """Server-side Gemini structured synthesis adapter."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def synthesize_research(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
        specialist_outputs: list[SpecialistOutput],
        validation_warnings: list[str],
    ) -> SynthesisOutput:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            raise ProviderNotConfiguredError("Gemini LLM", "GEMINI_API_KEY")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        compact_inputs = [
            {
                "agent": item.agent,
                "status": item.status,
                "summary": item.summary,
                "findings": [f.model_dump() for f in item.findings],
                "limitations": item.limitations,
            }
            for item in specialist_outputs
        ]
        prompt = (
            "You are the Research Synthesis agent for The Research Desk (educational equity research).\n"
            "Reconcile the specialist findings below into structured JSON matching SynthesisOutput.\n"
            "Rules:\n"
            "- Never provide buy/sell advice, target prices, or return guarantees.\n"
            "- Preserve disagreements instead of silently picking one side.\n"
            "- Never invent facts not present in the specialist evidence.\n"
            "- Do not include private chain-of-thought.\n"
            f"Company: {company.symbol} ({company.name})\n"
            f"Mode: {mode}\n"
            f"Question: {question}\n"
            f"Validation warnings: {json.dumps(validation_warnings)}\n"
            f"Specialist outputs: {json.dumps(compact_inputs)}\n"
        )
        response = client.models.generate_content(
            model=self._settings.gemini_model or "gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SynthesisOutput,
                temperature=0.2,
            ),
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty synthesis response.")
        logger.info("Gemini structured synthesis completed.")
        return SynthesisOutput.model_validate_json(response.text)

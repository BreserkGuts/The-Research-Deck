"""Provider protocol interfaces independent of orchestration logic."""

from typing import Protocol

from app.schemas.research import (
    CompanyContext,
    ResearchMode,
    SpecialistOutput,
    SynthesisOutput,
)


class MarketDataProvider(Protocol):
    """Protocol for ticker resolution and market/financial intelligence."""

    async def resolve_company(self, ticker: str) -> CompanyContext:
        """Resolve and verify a US-listed equity ticker."""
        ...

    async def fetch_market_intelligence(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        """Retrieve market performance, financial statements, and valuation ratios."""
        ...


class NewsProvider(Protocol):
    """Protocol for company/industry news and sentiment context."""

    async def fetch_news_sentiment(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        """Retrieve news articles, catalyst themes, and documented sentiment context."""
        ...


class MacroProvider(Protocol):
    """Protocol for macroeconomic indicators relevant to the company/sector."""

    async def fetch_macro_context(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        """Retrieve rates, inflation, growth, and sector-relevant macro context."""
        ...


class LLMProvider(Protocol):
    """Protocol for structured synthesis generation (never exposes raw chain-of-thought)."""

    async def synthesize_research(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
        specialist_outputs: list[SpecialistOutput],
        validation_warnings: list[str],
    ) -> SynthesisOutput:
        """Reconcile specialist findings into a structured, source-cited memo."""
        ...

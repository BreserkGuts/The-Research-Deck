"""Provider bundle and factory selected from server-side settings."""

from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.providers.interfaces import (
    LLMProvider,
    MacroProvider,
    MarketDataProvider,
    NewsProvider,
)
from app.providers.live import (
    LiveGeminiLLMProvider,
    LiveMacroProvider,
    LiveMarketDataProvider,
    LiveNewsProvider,
)
from app.providers.mock import (
    MockLLMProvider,
    MockMacroProvider,
    MockMarketDataProvider,
    MockNewsProvider,
)


@dataclass(slots=True)
class ProviderBundle:
    """Active provider implementations injected into orchestration."""

    market: MarketDataProvider
    news: NewsProvider
    macro: MacroProvider
    llm: LLMProvider
    mode: str


def build_providers(settings: Settings | None = None) -> ProviderBundle:
    """Instantiate mock or live providers strictly from server-side settings."""
    cfg = settings or get_settings()
    if cfg.research_provider_mode == "live":
        return ProviderBundle(
            market=LiveMarketDataProvider(cfg),
            news=LiveNewsProvider(cfg),
            macro=LiveMacroProvider(cfg),
            llm=LiveGeminiLLMProvider(cfg),
            mode="live",
        )
    return ProviderBundle(
        market=MockMarketDataProvider(),
        news=MockNewsProvider(),
        macro=MockMacroProvider(),
        llm=MockLLMProvider(),
        mode="mock",
    )

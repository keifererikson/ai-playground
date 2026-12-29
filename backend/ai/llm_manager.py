import os
import logging
from typing import Dict, Type

from .providers.base import LLMProvider
from .providers.openai_provider import OpenAIProvider
from .providers.anthropic_provider import AnthropicProvider
from ai.providers.gemini_provider import GeminiProvider

logger = logging.getLogger(__name__)


class LLMManager:
    """
    Manages multiple LLM providers using a Singleton design pattern.
    This ensures a single instance of LLMManager throughout the application.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LLMManager, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        self.providers: Dict[str, LLMProvider] = {}

        provider_registry: Dict[str, Type[LLMProvider]] = {
            "openai": OpenAIProvider,
            "anthropic": AnthropicProvider,
            "gemini": GeminiProvider,
        }

        for name, provider_class in provider_registry.items():
            api_key = os.getenv(f"{name.upper()}_API_KEY")
            if api_key:
                self.providers[name] = provider_class(api_key=api_key)

        if not self.providers:
            raise ValueError(
                "No LLM providers were initialized. Please set API keys in .env."
            )

    def resolve_provider(self, wanted: str | None = None) -> str:
        """Returns the wanted provider's name if available, otherwise the default."""
        if wanted in self.providers:
            return wanted
        default = os.getenv("DEFAULT_PROVIDER", "openai")
        if default in self.providers:
            return default
        if not self.providers:
            raise RuntimeError("No LLM providers are available.")
        return next(iter(self.providers))

    async def validate_providers(self):
        """Validates all initialized providers and removes those that fail."""
        validated_providers = {}
        for name, provider in self.providers.items():
            try:
                await provider.validate_credentials()
                validated_providers[name] = provider
                logger.info(f"\t✅ Provider '{name}' validated successfully.")
            except Exception as e:
                logger.warning(f"❌ Provider '{name}' validation failed: {e}")

        self.providers = validated_providers
        if not self.providers:
            raise RuntimeError("No valid LLM providers could be initialized.")

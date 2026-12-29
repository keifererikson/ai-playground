import logging

import anthropic
from langchain_anthropic import ChatAnthropic
from langchain_core.utils import convert_to_secret_str

from .base import LLMProvider

logger = logging.getLogger(__name__)


class AnthropicProvider(LLMProvider):
    """Concrete LLM provider for Anthropic models using langchain-anthropic.

    Anthropic does not provide an embedding service.
    """

    preferred_models = ("haiku",)

    def _chat_model(self, model: str, temperature: float | None) -> ChatAnthropic:
        options = {} if temperature is None else {"temperature": temperature}
        return ChatAnthropic(  # pyright: ignore
            model=model,  # pyright: ignore
            api_key=convert_to_secret_str(self.api_key),
            **options,
        )

    async def list_models(self) -> list[str]:
        """Lists available models from Anthropic."""
        try:
            client = anthropic.AsyncAnthropic(api_key=self.api_key)
            models = await client.models.list()
            return [model.id for model in models.data if "claude" in model.id]
        except Exception as e:
            logger.warning(f"Error listing Anthropic models: {e}")
            raise

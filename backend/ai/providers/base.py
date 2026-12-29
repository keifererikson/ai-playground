import logging
import time
from abc import ABC, abstractmethod
from typing import List

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)

MODEL_CACHE_SECONDS = 600


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    Providers hold no per-request state: the model and temperature are passed in
    with every call, so one visitor's choices never affect another's.
    """

    # Exact names or fragments of names, most preferred first. Providers retire
    # models, so these are preferences and never assumed to exist.
    preferred_models: tuple[str, ...] = ()

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("API key must be provided")
        self.api_key = api_key
        self._models: List[str] = []
        self._models_fetched_at: float | None = None

    @abstractmethod
    def _chat_model(self, model: str, temperature: float | None) -> BaseChatModel:
        """
        Build a chat client. A temperature of None leaves it at the model's default.
        """

    @abstractmethod
    async def list_models(self) -> List[str]:
        """
        Fetch the available models from the provider.
        """

    async def get_models(self) -> List[str]:
        """
        List available models, reusing a recent result when there is one.
        """
        now = time.monotonic()
        if (
            self._models_fetched_at is None
            or now - self._models_fetched_at > MODEL_CACHE_SECONDS
        ):
            self._models = await self.list_models()
            self._models_fetched_at = now
        return self._models

    async def resolve_model(self, wanted: str | None = None) -> str:
        """
        Return the wanted model if it is still available, otherwise a sensible default.
        """
        models = await self.get_models()
        if wanted in models:
            return wanted
        for preferred in self.preferred_models:
            if preferred in models:
                return preferred
        for preferred in self.preferred_models:
            for model in models:
                if preferred in model:
                    return model
        if not models:
            raise RuntimeError("The provider has no available models.")
        return models[0]

    async def generate_text(
        self, prompt: str, model: str, temperature: float | None
    ) -> str:
        """
        Generate text based on the given prompt.
        """
        messages = [HumanMessage(content=prompt)]
        try:
            response = await self._chat_model(model, temperature).ainvoke(messages)
        except Exception as e:
            # Some models only accept their default temperature.
            if temperature is None or "temperature" not in str(e).lower():
                logger.warning(f"Error generating text with '{model}': {e}")
                raise
            logger.info(f"'{model}' rejected the temperature. Retrying without it.")
            response = await self._chat_model(model, None).ainvoke(messages)
        return str(response.text)

    async def generate_embedding(self, text: str) -> List[float]:
        """
        Generate an embedding for the given text.
        This method is optional and may not be implemented by all providers.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support embeddings."
        )

    async def get_embedding_model(self) -> str | None:
        """
        Get the embedding model name, or None if embeddings are not supported.
        """
        return None

    async def validate_credentials(self) -> None:
        """
        Check the API key by listing models, which does not depend on any one model
        still existing. Raises if the key is invalid.
        """
        await self.get_models()

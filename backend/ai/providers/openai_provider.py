import logging
import re

from langchain_openai import ChatOpenAI
from langchain_core.utils import convert_to_secret_str
import openai

from .base import LLMProvider

logger = logging.getLogger(__name__)


class OpenAIProvider(LLMProvider):
    """Concrete LLM provider for OpenAI models using langchain-openai."""

    preferred_models = ("gpt-4.1-mini", "gpt-4o-mini", "mini", "nano")
    embedding_model = "text-embedding-3-small"

    def _chat_model(self, model: str, temperature: float | None) -> ChatOpenAI:
        options = {} if temperature is None else {"temperature": temperature}
        return ChatOpenAI(
            model=model,
            api_key=convert_to_secret_str(self.api_key),
            **options,
        )

    async def generate_embedding(self, text: str) -> list[float]:
        """Generates a text embedding for the given input text using OpenAI.

        Args:
            text: The input text to be converted into an embedding.
        Returns:
            A list of floats representing the text embedding.
        Raises:
            Exception: If the embedding generation fails.
        """
        try:
            client = openai.AsyncOpenAI(api_key=self.api_key)
            text_to_embed = text.replace("\n", " ")

            response = await client.embeddings.create(
                input=[text_to_embed], model=self.embedding_model
            )
            return response.data[0].embedding
        except Exception as e:
            logger.warning(f"Error generating OpenAI embedding: {e}")
            raise

    async def get_embedding_model(self) -> str:
        """Returns the name of the embedding model used.

        Returns:
            The embedding model name as a string.
        """
        return self.embedding_model

    async def list_models(self) -> list[str]:
        """Lists available models from OpenAI.

        Returns:
            A list of model names as strings.
        """
        try:
            client = openai.AsyncOpenAI(api_key=self.api_key)
            models = await client.models.list()

            excluded_substrings = [
                "ft:",
                "instruct",
                "preview",
                "vision",
                "image",
                "audio",
                "embed",
                "json",
                # Not usable through the chat completions API
                "transcribe",
                "tts",
                "realtime",
                "live",
                "search",
                "codex",
                "-pro",
            ]
            date_pattern = re.compile(r"\d{4}-\d{2}-\d{2}")

            filtered_models = [
                m.id
                for m in models.data
                if ("gpt-" in m.id or "o3" in m.id or "o4" in m.id)
                and not any(sub in m.id for sub in excluded_substrings)
                and not date_pattern.search(m.id)
            ]

            return sorted(filtered_models)
        except Exception as e:
            logger.warning(f"Error listing OpenAI models: {e}")
            raise

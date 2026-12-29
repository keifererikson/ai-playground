import logging

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.utils import convert_to_secret_str
import google.genai as genai

from .base import LLMProvider

logger = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """Concrete LLM provider for Google Gemini models using langchain-google-genai."""

    preferred_models = ("gemini-2.5-flash", "flash")
    embedding_model = "models/gemini-embedding-001"

    def _chat_model(
        self, model: str, temperature: float | None
    ) -> ChatGoogleGenerativeAI:
        options = {} if temperature is None else {"temperature": temperature}
        return ChatGoogleGenerativeAI(
            model=model,
            api_key=convert_to_secret_str(self.api_key),
            **options,
        )

    async def generate_embedding(self, text: str) -> list[float]:
        """Generates a text embedding for the given input text using Google."""
        try:
            async with genai.Client(api_key=self.api_key).aio as aclient:
                response = await aclient.models.embed_content(
                    model=self.embedding_model,
                    contents=text,
                )

                if (
                    response.embeddings
                    and len(response.embeddings) > 0
                    and response.embeddings[0].values is not None
                ):
                    return response.embeddings[0].values
                else:
                    raise ValueError("No embeddings returned from the API.")
        except Exception as e:
            logger.warning(f"Error generating Google embedding: {e}")
            raise

    async def get_embedding_model(self) -> str:
        """Returns the name of the embedding model used."""
        return self.embedding_model

    async def list_models(self) -> list[str]:
        """Lists available models from Google."""
        try:
            excluded_substrings = [
                "preview",
                "exp",
                "lite",
                "live",
                "robotics",
                "tts",
                "image",
                "audio",
                "aqa",
                "computer-use",
            ]

            filtered_models = []

            async with genai.Client(api_key=self.api_key).aio as aclient:
                async for model in await aclient.models.list():
                    if (
                        model.name
                        and "gemini" in model.name
                        and "embedding" not in model.name
                        and not any(sub in model.name for sub in excluded_substrings)
                    ):
                        model_name = model.name.replace("models/", "")
                        filtered_models.append(model_name)

            return sorted(filtered_models)
        except Exception as e:
            logger.warning(f"Error listing Google models: {e}")
            raise

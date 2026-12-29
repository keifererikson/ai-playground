from typing import List, Optional
from pydantic import BaseModel, Field


class TestPromptRequest(BaseModel):
    prompt: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        examples=[
            "An old robot tends to a rooftop garden. It finds a single, withered flower. Describe its thoughts."
        ],
    )
    provider: Optional[str] = Field(
        None, description="The provider to use. Defaults to the saved one."
    )
    model: Optional[str] = Field(
        None, description="The model to use. Defaults to the provider's default."
    )
    temperature: Optional[float] = Field(
        None, ge=0.0, le=2.0, description="The temperature to use (0.0 to 2.0)"
    )


class TestPromptResponse(BaseModel):
    response: str


class EmbeddingRequest(BaseModel):
    """Request model for generating text embeddings."""

    text: str = Field(
        ...,
        min_length=1,
        description="The input text to be converted into an embedding.",
        examples=["The quick brown fox jumps over the lazy dog."],
    )
    provider: Optional[str] = Field(
        None, description="The provider to use. Defaults to the saved one."
    )


class EmbeddingResponse(BaseModel):
    """Response model for text embeddings."""

    model: str
    embedding: List[float]


class ModelListResponse(BaseModel):
    """Response model for listing available models."""

    models: List[str] = Field(
        ...,
        description="A list of available model names.",
        examples=[["gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"]],
    )
    default_model: str
    embedding_model: str | None = None


class SettingsResponse(BaseModel):
    """Response model for the default settings a new visitor starts with."""

    provider: str
    model: str
    embedding_model: str | None = None
    temperature: float
    available_models: List[str]
    available_providers: List[str]

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from ai.llm_manager import LLMManager
from ai.providers.base import LLMProvider
from app.api.v1.dependencies import verify_captcha
from app.api.v1.schemas import (
    TestPromptRequest,
    TestPromptResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    ModelListResponse,
    SettingsResponse,
)
from app.database import get_db
from app import crud

router = APIRouter()


def find_provider(llm_manager: LLMManager, name: str, status_code: int) -> LLMProvider:
    """Looks up a provider the visitor asked for by name."""
    if name not in llm_manager.providers:
        raise HTTPException(
            status_code=status_code, detail=f"Provider '{name}' not found."
        )
    return llm_manager.providers[name]


async def default_provider_name(llm_manager: LLMManager, db: AsyncSession) -> str:
    """Returns the saved provider, or another one if it is no longer available."""
    db_settings = await crud.get_settings(db)
    try:
        return llm_manager.resolve_provider(db_settings and db_settings.provider)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get(
    "/providers/{provider_name}/models",
    response_model=ModelListResponse,
    summary="List available models for a provider",
)
async def get_models_for_provider(request: Request, provider_name: str):
    """Lists available models for the specified LLM provider."""
    provider = find_provider(request.app.state.llm_manager, provider_name, 404)
    try:
        return ModelListResponse(
            models=await provider.get_models(),
            default_model=await provider.resolve_model(),
            embedding_model=await provider.get_embedding_model(),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving models: {e}")


@router.get(
    "/settings", response_model=SettingsResponse, summary="Get default LLM settings"
)
async def get_settings(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Retrieves the settings a new visitor starts with. If the saved provider or model
    is no longer available, an available one is returned in its place.
    """
    llm_manager: LLMManager = request.app.state.llm_manager

    db_settings = await crud.get_settings(db)
    provider_name = await default_provider_name(llm_manager, db)
    provider = llm_manager.providers[provider_name]

    try:
        return SettingsResponse(
            provider=provider_name,
            model=await provider.resolve_model(db_settings and db_settings.model),
            embedding_model=await provider.get_embedding_model(),
            temperature=db_settings.temperature if db_settings else 0.7,
            available_models=await provider.get_models(),
            available_providers=list(llm_manager.providers.keys()),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving models: {e}")


@router.post(
    "/test",
    response_model=TestPromptResponse,
    summary="Test LLM with a prompt",
    dependencies=[Depends(verify_captcha)],
)
async def test_prompt(
    request: Request, payload: TestPromptRequest, db: AsyncSession = Depends(get_db)
):
    """Sends a prompt to the requested provider and model and returns the response."""
    llm_manager: LLMManager = request.app.state.llm_manager
    provider_name = payload.provider or await default_provider_name(llm_manager, db)
    provider = find_provider(llm_manager, provider_name, 400)

    try:
        model = await provider.resolve_model(payload.model)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving models: {e}")
    if payload.model and model != payload.model:
        raise HTTPException(
            status_code=400, detail=f"Model '{payload.model}' is not available."
        )

    try:
        return TestPromptResponse(
            response=await provider.generate_text(
                payload.prompt, model, payload.temperature
            )
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating text: {e}")


@router.post(
    "/embed",
    response_model=EmbeddingResponse,
    summary="Generate text embedding",
    dependencies=[Depends(verify_captcha)],
)
async def create_embedding(
    request: Request, payload: EmbeddingRequest, db: AsyncSession = Depends(get_db)
):
    """
    Generates a text embedding for the given input text.
    Returns the truncated embedding vector and the model used.
    """
    llm_manager: LLMManager = request.app.state.llm_manager
    provider_name = payload.provider or await default_provider_name(llm_manager, db)
    provider = find_provider(llm_manager, provider_name, 400)

    embedding_model = await provider.get_embedding_model()
    if embedding_model is None:
        raise HTTPException(
            status_code=400,
            detail=f"Provider '{provider_name}' does not support embeddings.",
        )

    try:
        embedding = await provider.generate_embedding(payload.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating embedding: {e}")
    return EmbeddingResponse(embedding=embedding[:10], model=embedding_model)

import contextlib
import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.api.v1.endpoints import playground
from ai.llm_manager import LLMManager
from app.database import AsyncSessionLocal, engine, Base
from app import crud

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)

logger = logging.getLogger(__name__)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application startup: Creating database tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created (if they didn't exist).")

    logger.info("Initializing and validating LLM providers...")
    llm_manager = LLMManager()

    try:
        await llm_manager.validate_providers()
    except Exception as e:
        logger.warning(f"CRITICAL: Unable to validate providers: {e}")

    app.state.llm_manager = llm_manager
    logger.info("LLM Manager initialized.")

    async with AsyncSessionLocal() as db:
        if not await crud.get_settings(db):
            logger.info("No settings found. Seeding database with defaults...")
            try:
                provider_name = llm_manager.resolve_provider()
                model = await llm_manager.providers[provider_name].resolve_model()
                await crud.create_default_settings(
                    db=db, provider=provider_name, model=model
                )
                logger.info(f"Default settings created: {provider_name} / {model}")
            except Exception as e:
                logger.warning(f"CRITICAL: Failed to create default settings: {e}")

    yield


app = FastAPI(
    lifespan=lifespan,
    title="AI Playground",
    description="An interactive platform to experiment with various AI models and providers.",
    version="0.0.1",
)

origins = [
    "http://localhost:3000",
    "https://ai-playground-blush.vercel.app",
    "https://aiplayground.keifer.dev",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    playground.router,
    prefix="/api/v1",
    tags=["Playground"],
)


@app.get("/")
def read_root():
    return {"Hello": "World"}

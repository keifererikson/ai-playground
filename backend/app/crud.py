from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from . import models


async def get_settings(db: AsyncSession) -> models.Settings | None:
    """Fetch the current settings from the database."""
    result = await db.execute(select(models.Settings).where(models.Settings.id == 1))
    return result.scalars().first()


async def create_default_settings(
    db: AsyncSession, provider: str, model: str
) -> models.Settings:
    """
    Creates the first, default settings row (ID=1) in the database.
    """
    new_settings = models.Settings(
        id=1, provider=provider, model=model, temperature=0.7
    )
    db.add(new_settings)
    await db.commit()
    await db.refresh(new_settings)
    return new_settings

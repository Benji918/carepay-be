from tortoise import Tortoise
from app.core.config import Settings

settings = Settings()


async def init_db():
    await Tortoise.init(
        db_url=settings.DATABASE_URL,
        modules={
            "models": [
                "app.modules.auth.models",
                "app.modules.hospitals.models",
                "app.modules.patients.models",
                "app.modules.payments.models",
            ]
        },
    )
    await Tortoise.generate_schemas()


async def close_db():
    await Tortoise.close_connections()

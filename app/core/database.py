from tortoise import Tortoise
from app.core.config import Settings

settings = Settings()

TORTOISE_ORM = {
    "connections": {"default": settings.DATABASE_URL,
                    "minsize": 5,
                    "maxsize": 10,
                    },
    "apps": {
        "models": {
            "models": [
                "app.modules.auth.models",
                "app.modules.hospitals.models",
                "app.modules.patients.models",
                "app.modules.payments.models",
                "app.modules.team_members.models",
                "aerich.models",
            ],
            "default_connection": "default",
        },
    },
}


async def init_db():
    await Tortoise.init(
        db_url=settings.DATABASE_URL,
        modules={
            "models": [
                "app.modules.auth.models",
                "app.modules.hospitals.models",
                "app.modules.patients.models",
                "app.modules.payments.models",
                "app.modules.team_members.models",
            ]
        },
        timezone="Africa/Lagos",
        # pool_min_size=5,
        # pool_max_size=10,
    )
    await Tortoise.generate_schemas()


async def close_db():
    await Tortoise.close_connections()

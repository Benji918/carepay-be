from tortoise import Tortoise
from app.core.config import Settings

settings = Settings()

TORTOISE_ORM = {
    "connections": {"default": settings.DATABASE_URL},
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
    db_url = settings.DATABASE_URL
    conn_char = "&" if "?" in db_url else "?"
    db_url = f"{db_url}{conn_char}min_size=5&max_size=10"
    await Tortoise.init(
        db_url=db_url,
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
    )
    await Tortoise.generate_schemas()


async def close_db():
    await Tortoise.close_connections()

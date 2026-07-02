from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "doctors" (
    "id" UUID NOT NULL PRIMARY KEY,
    "name" VARCHAR(255) NOT NULL,
    "email" VARCHAR(255) NOT NULL UNIQUE,
    "phone" VARCHAR(20) NOT NULL,
    "is_verified" BOOL NOT NULL DEFAULT False,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "hospital_id" UUID NOT NULL REFERENCES "hospitals" ("id") ON DELETE CASCADE
);"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "doctors";"""


MODELS_STATE = (
    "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"
)

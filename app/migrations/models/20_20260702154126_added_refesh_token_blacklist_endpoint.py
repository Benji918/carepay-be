from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "blacklisted_tokens" (
    "id" SERIAL NOT NULL PRIMARY KEY,
    "token" VARCHAR(500) NOT NULL UNIQUE,
    "blacklisted_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "expires_at" TIMESTAMPTZ
);"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "blacklisted_tokens";"""


MODELS_STATE = (
    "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"
)

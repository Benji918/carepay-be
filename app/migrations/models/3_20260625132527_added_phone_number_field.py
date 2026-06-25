from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" ADD "phone_number" VARCHAR(20) UNIQUE;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP INDEX IF EXISTS "uid_users_phone_n_9f5149";
        ALTER TABLE "users" DROP COLUMN "phone_number";"""


MODELS_STATE = (
    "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"
    "8F63cj6Q=="
)

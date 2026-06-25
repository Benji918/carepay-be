from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" ALTER COLUMN "phone_number" DROP NOT NULL;
        ALTER TABLE "users" ALTER COLUMN "name" DROP NOT NULL;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" ALTER COLUMN "phone_number" SET NOT NULL;
        ALTER TABLE "users" ALTER COLUMN "name" SET NOT NULL;"""


MODELS_STATE = (
    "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"
)

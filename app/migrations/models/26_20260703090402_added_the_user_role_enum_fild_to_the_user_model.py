from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" ALTER COLUMN "role" SET DEFAULT 'clerk';
        ALTER TABLE "users" ALTER COLUMN "role" TYPE VARCHAR(5) USING "role"::VARCHAR(5);
        COMMENT ON COLUMN "users"."role" IS 'ADMIN: admin
CLERK: clerk';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" ALTER COLUMN "role" TYPE VARCHAR(20) USING "role"::VARCHAR(20);
        ALTER TABLE "users" ALTER COLUMN "role" DROP DEFAULT;
        COMMENT ON COLUMN "users"."role" IS NULL;"""


MODELS_STATE = (
    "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"
    "/wGDahvP"
)

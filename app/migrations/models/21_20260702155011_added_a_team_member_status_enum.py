from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "team_members" ALTER COLUMN "status" TYPE VARCHAR(8) USING "status"::VARCHAR(8);
        COMMENT ON COLUMN "team_members"."status" IS 'PENDING: pending
ACCEPTED: accepted
REVOKED: revoked
DECLINED: declined';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "team_members" ALTER COLUMN "status" TYPE VARCHAR(20) USING "status"::VARCHAR(20);
        COMMENT ON COLUMN "team_members"."status" IS NULL;"""


MODELS_STATE = (
    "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"
    "ZLhY4kjDKrjMOtPsU7x8/z+AVhOb"
)

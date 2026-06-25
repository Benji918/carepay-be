from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "team_members" DROP CONSTRAINT IF EXISTS "team_members_email_key";
        DROP INDEX IF EXISTS "uid_team_member_email_237968";
        ALTER TABLE "team_members" ALTER COLUMN "user_id" DROP NOT NULL;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "team_members" ALTER COLUMN "user_id" SET NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS "uid_team_member_email_237968" ON "team_members" ("email");"""


MODELS_STATE = (
    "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"
    "LMzOXoiYsOyFZEgTZi+cVCh8/T/HukqE"
)

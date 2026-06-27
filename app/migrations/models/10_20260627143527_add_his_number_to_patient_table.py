from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "patients" ADD "his_number" VARCHAR(30);
        ALTER TABLE "patients" DROP COLUMN "ward";"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "patients" ADD "ward" VARCHAR(11) NOT NULL;
        ALTER TABLE "patients" DROP COLUMN "his_number";
        COMMENT ON COLUMN "patients"."ward" IS 'EMERGENCY: Emergency\nICU: ICU\nOUT_PATIENT: Out-Patient\nIN_PATIENT: In-Patient\nCHRONIC: Chronic';"""


MODELS_STATE = (
    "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"
    "6IWYCY9eSLs0UfTCQYXCt38B6aHAbg=="
)

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "patients" ADD "ward" VARCHAR(11) NOT NULL;
        ALTER TABLE "patients" RENAME COLUMN "last_name" TO "full_name";
        ALTER TABLE "patients" DROP COLUMN "date_of_birth";
        ALTER TABLE "patients" DROP COLUMN "address";
        ALTER TABLE "patients" DROP COLUMN "first_name";
        COMMENT ON COLUMN "patients"."ward" IS 'EMERGENCY: Emergency\nICU: ICU\nOUT_PATIENT: Out-Patient\nIN_PATIENT: In-Patient\nCHRONIC: Chronic';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "patients" ADD "date_of_birth" DATE;
        ALTER TABLE "patients" ADD "address" TEXT;
        ALTER TABLE "patients" ADD "first_name" VARCHAR(100) NOT NULL;
        ALTER TABLE "patients" RENAME COLUMN "full_name" TO "last_name";
        ALTER TABLE "patients" DROP COLUMN "ward";"""


MODELS_STATE = (
    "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"
)

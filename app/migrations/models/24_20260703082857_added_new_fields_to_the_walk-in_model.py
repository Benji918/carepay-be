from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "walk_in_patients" RENAME COLUMN "full_name" TO "patient_name";
        ALTER TABLE "walk_in_patients" ADD "his_number" VARCHAR(30);
        ALTER TABLE "walk_in_patients" DROP COLUMN "phone";"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "walk_in_patients" ADD "phone" VARCHAR(20) NOT NULL;
        ALTER TABLE "walk_in_patients" RENAME COLUMN "patient_name" TO "full_name";
        ALTER TABLE "walk_in_patients" DROP COLUMN "his_number";"""


MODELS_STATE = (
    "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"
)

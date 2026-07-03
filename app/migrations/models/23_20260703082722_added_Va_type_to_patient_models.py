from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "admission_patients" ADD "nomba_virtual_account_type" VARCHAR(10) NOT NULL DEFAULT 'static_va';
        ALTER TABLE "walk_in_patients" ADD "nomba_virtual_account_type" VARCHAR(10) NOT NULL DEFAULT 'dynmaic_va';
        COMMENT ON COLUMN "admission_patients"."nomba_virtual_account_type" IS 'STATIC_VA: static_va\nDYNAMIC_VA: dynmaic_va';
COMMENT ON COLUMN "walk_in_patients"."nomba_virtual_account_type" IS 'STATIC_VA: static_va\nDYNAMIC_VA: dynmaic_va';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "walk_in_patients" DROP COLUMN "nomba_virtual_account_type";
        ALTER TABLE "admission_patients" DROP COLUMN "nomba_virtual_account_type";"""


MODELS_STATE = (
    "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"
    "S9juzJEzFk8XCx2JaGVXCdtqc5pHj5/n9NY59o"
)

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "admission_patients" (
    "id" UUID NOT NULL PRIMARY KEY,
    "full_name" VARCHAR(100) NOT NULL,
    "phone" VARCHAR(20) NOT NULL,
    "ward" VARCHAR(11) NOT NULL,
    "patient_type" VARCHAR(9) NOT NULL DEFAULT 'admission',
    "his_number" VARCHAR(30),
    "nomba_account_ref" VARCHAR(255) UNIQUE,
    "nomba_bank_account_number" VARCHAR(20),
    "nomba_bank_account_name" VARCHAR(255),
    "nomba_bank_name" VARCHAR(255),
    "nomba_account_holder_id" VARCHAR(255),
    "nomba_account_status" VARCHAR(20) NOT NULL DEFAULT 'pending',
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "hospital_id" UUID NOT NULL REFERENCES "hospitals" ("id") ON DELETE RESTRICT,
    "user_id" UUID NOT NULL UNIQUE REFERENCES "users" ("id") ON DELETE CASCADE
);
COMMENT ON COLUMN "admission_patients"."ward" IS 'EMERGENCY: Emergency\nICU: ICU\nOUT_PATIENT: Out-Patient\nIN_PATIENT: In-Patient\nCHRONIC: Chronic';
COMMENT ON COLUMN "admission_patients"."patient_type" IS 'ADMISSION: admission\nWALK_IN: walk_in';
        CREATE TABLE IF NOT EXISTS "walk_in_patients" (
    "id" UUID NOT NULL PRIMARY KEY,
    "full_name" VARCHAR(100) NOT NULL,
    "phone" VARCHAR(20) NOT NULL,
    "patient_location" VARCHAR(255) NOT NULL,
    "amount" DECIMAL(12,2) NOT NULL,
    "payer_name" VARCHAR(100) NOT NULL,
    "nomba_account_ref" VARCHAR(255) UNIQUE,
    "nomba_bank_account_number" VARCHAR(20),
    "nomba_bank_account_name" VARCHAR(255),
    "nomba_bank_name" VARCHAR(255),
    "nomba_account_holder_id" VARCHAR(255),
    "nomba_account_status" VARCHAR(20) NOT NULL DEFAULT 'pending',
    "paid" BOOL NOT NULL DEFAULT False,
    "paid_at" TIMESTAMPTZ,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "hospital_id" UUID NOT NULL REFERENCES "hospitals" ("id") ON DELETE RESTRICT
);
        ALTER TABLE "hospitals" ADD "nomba_sub_account_id" VARCHAR(255);
        DROP TABLE IF EXISTS "patients";"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "hospitals" DROP COLUMN "nomba_sub_account_id";
        DROP TABLE IF EXISTS "walk_in_patients";
        DROP TABLE IF EXISTS "admission_patients";"""


MODELS_STATE = (
    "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"
)

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "users" (
    "id" UUID NOT NULL PRIMARY KEY,
    "email" VARCHAR(255) NOT NULL UNIQUE,
    "password_hash" VARCHAR(255) NOT NULL,
    "role" VARCHAR(20) NOT NULL,
    "is_active" BOOL NOT NULL DEFAULT True,
    "is_verified" BOOL NOT NULL DEFAULT False,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS "hospitals" (
    "id" UUID NOT NULL PRIMARY KEY,
    "name" VARCHAR(255) NOT NULL,
    "email" VARCHAR(255) NOT NULL UNIQUE,
    "phone" VARCHAR(20) NOT NULL,
    "address" TEXT NOT NULL,
    "is_verified" BOOL NOT NULL DEFAULT False,
    "nomba_account_id" VARCHAR(255),
    "nomba_onboarded" BOOL NOT NULL DEFAULT False,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "user_id" UUID NOT NULL UNIQUE REFERENCES "users" ("id") ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS "patients" (
    "id" UUID NOT NULL PRIMARY KEY,
    "first_name" VARCHAR(100) NOT NULL,
    "last_name" VARCHAR(100) NOT NULL,
    "phone" VARCHAR(20) NOT NULL,
    "date_of_birth" DATE,
    "address" TEXT,
    "ward" VARCHAR(11) NOT NULL,
    "patient_type" VARCHAR(9) NOT NULL DEFAULT 'admission',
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
COMMENT ON COLUMN "patients"."ward" IS 'EMERGENCY: Emergency\nICU: ICU\nOUT_PATIENT: Out-Patient\nIN_PATIENT: In-Patient\nCHRONIC: Chronic';
COMMENT ON COLUMN "patients"."patient_type" IS 'ADMISSION: admission\nWALK_IN: walk_in';
CREATE TABLE IF NOT EXISTS "invoices" (
    "id" UUID NOT NULL PRIMARY KEY,
    "invoice_number" VARCHAR(100) NOT NULL UNIQUE,
    "description" TEXT NOT NULL,
    "amount" DECIMAL(12,2) NOT NULL,
    "amount_paid" DECIMAL(12,2) NOT NULL DEFAULT 0,
    "status" VARCHAR(14) NOT NULL DEFAULT 'pending',
    "due_date" DATE,
    "paid_at" TIMESTAMPTZ,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "hospital_id" UUID NOT NULL REFERENCES "hospitals" ("id") ON DELETE RESTRICT,
    "patient_id" UUID NOT NULL REFERENCES "patients" ("id") ON DELETE RESTRICT
);
COMMENT ON COLUMN "invoices"."status" IS 'DRAFT: draft\nPENDING: pending\nPAID: paid\nPARTIALLY_PAID: partially_paid\nOVERDUE: overdue\nCANCELLED: cancelled';
CREATE TABLE IF NOT EXISTS "transactions" (
    "id" UUID NOT NULL PRIMARY KEY,
    "nomba_transaction_id" VARCHAR(255) UNIQUE,
    "nomba_session_id" VARCHAR(255),
    "nomba_account_ref" VARCHAR(255),
    "amount" DECIMAL(12,2) NOT NULL,
    "currency" VARCHAR(10) NOT NULL DEFAULT 'NGN',
    "narration" TEXT,
    "sender_account_name" VARCHAR(255),
    "sender_bank_name" VARCHAR(255),
    "status" VARCHAR(10) NOT NULL DEFAULT 'pending',
    "source" VARCHAR(20) NOT NULL DEFAULT 'webhook',
    "webhook_event_id" VARCHAR(255) UNIQUE,
    "reconciled_at" TIMESTAMPTZ,
    "reconciliation_note" TEXT,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "hospital_id" UUID NOT NULL REFERENCES "hospitals" ("id") ON DELETE RESTRICT,
    "invoice_id" UUID REFERENCES "invoices" ("id") ON DELETE SET NULL,
    "patient_id" UUID REFERENCES "patients" ("id") ON DELETE RESTRICT
);
COMMENT ON COLUMN "transactions"."status" IS 'PENDING: pending\nSUCCESS: success\nFAILED: failed\nREVERSED: reversed\nRECONCILED: reconciled';
CREATE TABLE IF NOT EXISTS "webhook_events" (
    "id" UUID NOT NULL PRIMARY KEY,
    "event_id" VARCHAR(255) NOT NULL UNIQUE,
    "event_type" VARCHAR(100) NOT NULL,
    "payload" JSONB NOT NULL,
    "processed" BOOL NOT NULL DEFAULT False,
    "processing_error" TEXT,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS "aerich" (
    "id" SERIAL NOT NULL PRIMARY KEY,
    "version" VARCHAR(255) NOT NULL,
    "app" VARCHAR(100) NOT NULL,
    "content" JSONB NOT NULL
);"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        """


MODELS_STATE = (
    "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"
)

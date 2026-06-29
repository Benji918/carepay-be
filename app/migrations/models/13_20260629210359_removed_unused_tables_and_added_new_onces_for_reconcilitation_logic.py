from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP INDEX IF EXISTS "uid_transaction_webhook_fc0026";
        ALTER TABLE "transactions" DROP CONSTRAINT IF EXISTS "fk_transact_invoices_55c3b241";
        CREATE TABLE IF NOT EXISTS "reconciliation_issues" (
    "id" UUID NOT NULL PRIMARY KEY,
    "internal_status" VARCHAR(10) NOT NULL,
    "nomba_status" VARCHAR(50) NOT NULL,
    "resolution_status" VARCHAR(9) NOT NULL DEFAULT 'pending',
    "notes" TEXT,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "transaction_id" UUID NOT NULL REFERENCES "transactions" ("id") ON DELETE CASCADE
);
COMMENT ON COLUMN "reconciliation_issues"."internal_status" IS 'PENDING: pending\nSUCCESS: success\nFAILED: failed\nREVERSED: reversed\nRECONCILED: reconciled';
COMMENT ON COLUMN "reconciliation_issues"."resolution_status" IS 'PENDING: pending\nRESOLVED: resolved\nESCALATED: escalated';
COMMENT ON TABLE "reconciliation_issues" IS 'Records a status mismatch discovered during reconciliation.';
        ALTER TABLE "transactions" DROP COLUMN "invoice_id";
        ALTER TABLE "transactions" DROP COLUMN "webhook_event_id";
        DROP TABLE IF EXISTS "invoices";
        DROP TABLE IF EXISTS "webhook_events";"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "transactions" ADD "invoice_id" UUID;
        ALTER TABLE "transactions" ADD "webhook_event_id" VARCHAR(255) UNIQUE;
        ALTER TABLE "walk_in_patients" ADD "patient_type" VARCHAR(9) NOT NULL DEFAULT 'walk_in';
        COMMENT ON COLUMN "walk_in_patients"."patient_type" IS 'ADMISSION: admission\nWALK_IN: walk_in';
        DROP TABLE IF EXISTS "reconciliation_issues";
        ALTER TABLE "transactions" ADD CONSTRAINT "fk_transact_invoices_55c3b241" FOREIGN KEY ("invoice_id") REFERENCES "invoices" ("id") ON DELETE SET NULL;"""


MODELS_STATE = (
    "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"
    "8HXMkDfg=="
)

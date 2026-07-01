from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "admission_patients" DROP CONSTRAINT IF EXISTS "admission_patients_user_id_key";
        DROP INDEX IF EXISTS "uid_admission_p_user_id_f7f372";
        ALTER TABLE "admission_patients" DROP CONSTRAINT IF EXISTS "fk_admissio_users_fc168d5e";
        ALTER TABLE "walk_in_patients" ADD "user_id" UUID NOT NULL;
        ALTER TABLE "admission_patients" ADD CONSTRAINT "fk_admissio_users_fc168d5e" FOREIGN KEY ("user_id") REFERENCES "users" ("id") ON DELETE CASCADE;
        ALTER TABLE "walk_in_patients" ADD CONSTRAINT "fk_walk_in__users_fff32098" FOREIGN KEY ("user_id") REFERENCES "users" ("id") ON DELETE CASCADE;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "admission_patients" DROP CONSTRAINT IF EXISTS "fk_admissio_users_fc168d5e";
        ALTER TABLE "walk_in_patients" DROP CONSTRAINT IF EXISTS "fk_walk_in__users_fff32098";
        ALTER TABLE "walk_in_patients" DROP COLUMN "user_id";
        ALTER TABLE "admission_patients" ADD CONSTRAINT "fk_admissio_users_fc168d5e" FOREIGN KEY ("user_id") REFERENCES "users" ("id") ON DELETE CASCADE;
        CREATE UNIQUE INDEX IF NOT EXISTS "uid_admission_p_user_id_f7f372" ON "admission_patients" ("user_id");"""


MODELS_STATE = (
    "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"
)

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" ADD "name" VARCHAR(100);
        ALTER TABLE "users" ALTER COLUMN "phone_number" DROP NOT NULL;
        ALTER TABLE "hospitals" ADD "state" VARCHAR(6);
        ALTER TABLE "hospitals" ADD "hospital_type" VARCHAR(10);
        ALTER TABLE "hospitals" ALTER COLUMN "address" DROP NOT NULL;
        COMMENT ON COLUMN "hospitals"."state" IS 'LAGOS: lagos\nABUJA: abuja\nRIVERS: rivers\nKANO: kano\nENUGU: enugu';
COMMENT ON COLUMN "hospitals"."hospital_type" IS 'FEDERAL: federal\nGOVERNMENT: government\nPRIVATE: private';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "users" DROP COLUMN "name";
        ALTER TABLE "users" ALTER COLUMN "phone_number" SET NOT NULL;
        ALTER TABLE "hospitals" DROP COLUMN "state";
        ALTER TABLE "hospitals" DROP COLUMN "hospital_type";
        ALTER TABLE "hospitals" ALTER COLUMN "address" SET NOT NULL;"""


MODELS_STATE = (
    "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"
)

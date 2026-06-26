from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "hospitals" ADD "record_management" VARCHAR(5);
        COMMENT ON COLUMN "hospitals"."state" IS 'LAGOS: lagos
ABUJA: abuja
RIVERS: rivers
KANO: kano
ENUGU: enugu
ONDO: ondo
EKITI: ekiti
OSUN: osun
OYO: oyo
OGUN: ogun
IMO: imo
EDO: edo';
        COMMENT ON COLUMN "hospitals"."record_management" IS 'PAPER: paper\nHIS: his';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "hospitals" DROP COLUMN "record_management";
        COMMENT ON COLUMN "hospitals"."state" IS 'LAGOS: lagos
ABUJA: abuja
RIVERS: rivers
KANO: kano
ENUGU: enugu';"""


MODELS_STATE = (
    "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"
    "4ev/AflJ3y0="
)

import logging
from app.core.celery import celery_app
from app.modules.patients.models import WalkInPatient
from app.modules.payments.service import PaymentService

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="payments.suspend_walkin_account",
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
)
def suspend_walkin_account_task(self, walk_in_id: str):
    import asyncio
    try:
        asyncio.get_event_loop().run_until_complete(
            _suspend_walkin_account(walk_in_id)
        )
        logger.info("Walk-in account %s suspended successfully", walk_in_id)
    except Exception as e:
        logger.error("Failed to suspend walk-in account %s: %s", walk_in_id, e)
        raise self.retry(exc=e)


async def _suspend_walkin_account(walk_in_id: str):
    walk_in = await WalkInPatient.get(id=walk_in_id).select_related("hospital")
    if not walk_in.nomba_account_holder_id:
        logger.warning("Walk-in %s has no nomba_account_holder_id, skipping suspension", walk_in_id)
        return
    service = PaymentService()
    await service.suspend_virtual_account(walk_in.hospital, walk_in)

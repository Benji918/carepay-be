import logging
from datetime import datetime, timezone, timedelta
from app.core.celery import celery_app
from app.modules.reconciliation.service import ReconciliationService
from app.modules.hospitals.models import Hospital
from app.modules.payments.nomba import NombaAuthService
from app.core.redis import get_redis

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="reconciliation.run_daily",
    max_retries=3,
    default_retry_delay=300,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
)
def run_daily_reconciliation(self):
    import asyncio
    try:
        asyncio.get_event_loop().run_until_complete(
            ReconciliationService().run_full_reconciliation()
        )
        logger.info("Daily reconciliation completed successfully")
    except Exception as e:
        logger.error("Reconciliation failed: %s", e)
        raise self.retry(exc=e)


@celery_app.task(
    bind=True,
    name="reconciliation.requery_pending_transactions",
    max_retries=5,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
)
def requery_pending_transactions(self):
    import asyncio
    asyncio.get_event_loop().run_until_complete(
        ReconciliationService().requery_stale_pending()
    )


@celery_app.task(
    bind=True,
    name="payments.token_refresh_heartbeat",
    max_retries=3,
)
def token_refresh_heartbeat(self):
    import asyncio
    asyncio.get_event_loop().run_until_complete(
        _refresh_all_hospital_tokens()
    )


async def _refresh_all_hospital_tokens():
    nomba_auth = NombaAuthService()
    redis = await get_redis()
    hospitals = await Hospital.filter(nomba_onboarded=True, is_verified=True)

    for hospital in hospitals:
        cache_key = f"nomba:access_token:{hospital.id}"
        ttl = await redis.ttl(cache_key)

        if ttl <= 300:
            try:
                await nomba_auth.get_access_token(hospital)
                logger.info("Proactively refreshed token for hospital %s", hospital.id)
            except Exception as e:
                logger.error("Token refresh failed for hospital %s: %s", hospital.id, e)

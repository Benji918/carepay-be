from app.modules.payments.models import Payment
from app.core.celery import celery



@celery.task(

    bind=True,

    max_retries=5

)

def retry_failed_transfer(
    self,
    payment_id
):


    try:

        reconcile(payment_id)


    except Exception as e:


        raise self.retry(

            countdown=60,

            exc=e

        )


@celery.task
def reconcile_pending_payments():


    payments = Payment.filter(
        status="PENDING"
    )


    for payment in payments:

        check_nomba_status(
            payment
        )

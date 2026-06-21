from fastapi import APIRouter
from app.modules.payments.models import Payment

router=APIRouter()



@router.post("/nomba/webhook")
async def webhook(payload:dict):


    transaction_id = (
        payload["transaction"]["reference"]
    )


    exists = await Payment.filter(
        transaction_ref=transaction_id
    ).exists()


    if exists:

        return {
            "message":"duplicate"
        }


    await Payment.create(

        transaction_ref=transaction_id,

        amount=
        payload["transaction"]["amount"],

        status="SUCCESS"

    )


    return {
        "status":"ok"
    }
from fastapi import APIRouter
from app.core.vault import VaultService


router = APIRouter()


vault = VaultService()



@router.post("/users/onboard")
def onboard(data:dict):


    encrypted = vault.encrypt(

        data["nomba_key"]

    )


    vault.save_secret(

        user_id="john",

        encrypted_secret=encrypted

    )


    return {

        "status":"stored"

    }
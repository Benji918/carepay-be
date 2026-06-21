import httpx

from app.core.vault import VaultService


vault=VaultService()



async def create_virtual_account(
    hospital
):


    credentials = vault.decrypt(
        hospital.nomba_secret
    )


    async with httpx.AsyncClient() as client:


        response = await client.post(

        "https://api.nomba.com/v1/accounts/virtual",

        headers={"Authorization": f"Bearer {credentials}" },


        json={

        "accountRef":
        str(hospital.id),

        "accountName":
        hospital.name,

        "currency":
        "NGN"

        })


    return response.json()
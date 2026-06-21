import hvac
from app.core.config import settings



class VaultService:


    def __init__(self):

        self.client = hvac.Client(

            url=settings.VAULT_URL,

            token=settings.VAULT_TOKEN

        )



    def encrypt(self,value:str):

        result = (
            self.client
            .secrets
            .transit
            .encrypt_data(

            name="carepay-key",

            plaintext=value.encode().hex()

        ))


        return result["data"]["ciphertext"]




    def decrypt(self,value:str):


        result=(

        self.client
        .secrets
        .transit
        .decrypt_data(

            name="carepay-key",

            ciphertext=value

        ))


        return bytes.fromhex(

            result["data"]["plaintext"]

        ).decode()
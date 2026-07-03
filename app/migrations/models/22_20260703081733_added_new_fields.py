from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "admission_patients" ADD "doctor_id" UUID;
        ALTER TABLE "transactions" ADD "patient_type" VARCHAR(20);
        ALTER TABLE "transactions" ADD "patient_name" VARCHAR(255);
        ALTER TABLE "transactions" ADD "patient_phone" VARCHAR(20);
        ALTER TABLE "admission_patients" ADD CONSTRAINT "fk_admissio_doctors_fea66dbb" FOREIGN KEY ("doctor_id") REFERENCES "doctors" ("id") ON DELETE SET NULL;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE "admission_patients" DROP CONSTRAINT IF EXISTS "fk_admissio_doctors_fea66dbb";
        ALTER TABLE "transactions" DROP COLUMN "patient_type";
        ALTER TABLE "transactions" DROP COLUMN "patient_name";
        ALTER TABLE "transactions" DROP COLUMN "patient_phone";
        ALTER TABLE "admission_patients" DROP COLUMN "doctor_id";"""


MODELS_STATE = (
    "eJztXetz2rgW/1c8fOrOpJ1NmrZZ5s6dIcRNvSGQIdB9scMIW4Autsz6kTSz0//9HvmB38"
    "Q2GGyqL3lIOrL0O5KOzkPSvy1NV7BqvrtWkbxSiWlhZaSvMG21hX9bFGkY/sgscya00Hod"
    "lGAJFpqpDtEsKD21WHEnG81My0CyBSXmSDUxJCnYlA2ytojOvkptVWWJugwFCV0ESTYl/9"
    "gY6lpga4kNyPjrb0gmVMHfsOn/u15N5wSrSqQDRGHfdtKn1svaSZOo9dkpyL42m8q6ams0"
    "KLx+sZY63ZQm1GKpC0yxgaBLkGYZNms+a53XZ79HbkuDIm4TQzQKniNbtULdzYmBrFOGH7"
    "TGdDq4YF95e3F++eny6v3Hyyso4rRkk/Lpu9u9oO8uoYNAf9T67uQjC7klHBgD3CyfzVHo"
    "uktkpGO3IYjBB42Ow+eDdVT8NPRtqmK6sJbw74eff96C1tfOsPulM3wDpX5ifdFhGLsjve"
    "9lXbh5DNIAwvA0QFYSyxuAwyIaTsczSR0DVvHI3/l/lIHZTwhwDubmnoA2MFIGVH3xeLgF"
    "55F0Lz6OOvcPrCeaaf6jOjB1RiLLuXBSX2Kpbz7GWLKpRPhNGn0R2L/Cn4O+6CCom9bCcL"
    "4YlBv92WJtQralT6n+PEVKaLj5qT4wEQbjb2sCtZVgbpRyD4z1mntAvjaEj363E4xkEmO+"
    "Cq19LGEGc+4ZGco0kaNf6Fllk1nahRZPQRQtHD4wNFk7Pck6Nh15lpC4TvpWKWtDiZoJ1v"
    "FYuikgWW2bKO8YTTUCovWfuU1lhoHgfIn9uPxvq5Ih78iH9+4YDo9Op3fbJa3zu4Cg9cuX"
    "krOHXyeigvY8l6A93yJoz5OCFmuIqEUg3BA0ca9y8eFDDgihVCaETl4UwjUyzWcdFrMlMp"
    "dFoEwQ7gfSQ4/LSkA1dLXQzPbLNxTCPDP7IntiXyTm9RpQwFNqazNXFuYekzG6vayUB57k"
    "eweTwG4ThOFTyoi81mHgIZohucN0MSRnQFjV0NzAu29RfT0Y9CIb02tpFINxfH8tghRy0I"
    "VCxHLNBp7SHGAqg25TTruLUnLNrmaanb1WSjI2SskZe1TGOo0voOgFAwApGjFNwG0KbTRW"
    "KWumV8HnuyFWkYNwkt+eLtfxK3uAgjhpTqwH17/7Q9lPDbgf4PKM1NWU7AWV36Aq6QQgsT"
    "DSphpmmw1zSdbmbqiMoLZ77O9caqfNZSJSyEYSgLfUzTWxUIr25oM2oHikw4/XofsSqqtZ"
    "wBWwF93osqWnWoy8nLNtNiPFKcOtRtxq1DDdsgr1nJuNdjcbMU27sGre4HFYhVr+hA0C9a"
    "WsjK8p5mHKA6rmReUF1825Csd1c87YpG4e5quvCkyL7RFjZPvcLB7Vif7K3jBh1cijU33W"
    "DUwW9A6/OFhK0BZE5TR5XFylqpF6DskGet5oH/EhAt2EzmFXcHQ7j93Ojdj6XswqtHbNFj"
    "sq+yUMQzXTXKsKi9gMvBRFNzwos1Vdn+lc2eXKbsOUDK7s1hJCruzuquzCXhAmfYrQHOFv"
    "GSHZIZKGBDxt25GLv48im3EfrDf3nd9/imzIe4P+rV88BG63N7iOgbrZ3TjApA5PkdpaYs"
    "eXvov2KznykG19Fm/EYacHBFiBT6oTejv4Kg7792J/1BYW+hM2qAZbpgl9GEpfQXtpC2uD"
    "PEHbWiWG+nm+qLQtQWnxoQ44W6W5sSE+Nhd6ndvBY1tQ0UI3J7RzPf610xbQzP4fmlCAXR"
    "xCJqCODci96/QHbWGFqD6hYn98O24LmNoLe0IH/RvI0anCcu6kkQQ5K2IRyHkc9yHHtCn8"
    "/Qcr9AJlBrdO6oKlSveQSjRGySrBil6Gvx9zsDeu+Qbc/ZgI7MIyC3lzd6+at3Evw+jUio"
    "67zrUeOg/iEGYTWmNjQr9IwOIlMcugnkcGZ0vghPzlptKKTKVU12ZoimRZt6mVan7ZstVO"
    "oW2IoD7AltFFx7RnO6GbpOcIRxHW6UxHhlJ4YUih5osD96OcoLmd+1FOlLEJPwo7F1bQhx"
    "IiOaz9sTbekzzW/1DwVHmTfxClVb85kSvcsQY+kLpC4wfH7geYk4mPNRA1keNk2DU2Nqip"
    "yXiE4oV3xKNIrHCd4Eh6DqPiKwmLHwWc02/tn56uqcR61WMdEsg5vNU7eVoT62+KxzVtjc"
    "72vKZLCO6CbbQLdg7fmhb1w0aImukEq+TAOvck7upJZOteWaO7T3ts54p4Lw5vxX73j7Yg"
    "atiAD8svEyp1x20BfkzoYDyaPnRGkuPxGtjWW2/1hTL9IEOiQXr3y3DQl7ptobs0dErkUq"
    "6w8zzj/Tx7uJ8n7xZwmreTfzJex+F4F4iz5Jrc6tzcS4+P0qDfFjbFJvS3Tu9uKkGapxCU"
    "YcMvObjwSyYTfonzYEnMEgfpo1SNNDq/z7P0vM9eet4nlp6ox8PA8/LuEo+4ifcTVGfLny"
    "G62iBUfMxuraSRQ7iCOByN4ZJi9sUy0ZCaEYmzIYpbfF2qdx51LRHdguCN2JXuO7035xdn"
    "FzFviA/uZcYiEB1lRYMUs6to5jCteEnYAV+O63YhttRVJcNpkFeURargOKfjzOK67BSjX1"
    "6QA/oD7n/XmCoMxfqKM+6iPglPJndRnyhjEy4Q15Na0EkdIdrBRlurzeerFll+PnJ35OoT"
    "EVFnxLacKE33yRU+TVrWK3c8T+VZUb9c2oTdA3Knfw53CCJlKHVHrRRBsQcAc4fd1Od8bR"
    "y9iPyLYPcojoT+uNfLd4j5WPEY9UG20pPL0bCdFGd6Iq4n25OeFlDE/ejcj95AFzD3o9fS"
    "dOL7VVVd3iz2ucFMoW0orlWY/o7tZKmX8lHKy7JGL7DfLrpaRqmaOSIrWS6557qquc491w"
    "eSV9zvyv2uzceV+1253/UE/K5RkMq/hritHv424hHeRozuwdOWp62n6n0SfpQ+rs6QMr7s"
    "EBmfDUeeDTzU5CQiEnioyYkylt8qzaMm6hI1wf3/O/v/eeBJ3sCTbM9/lc7uIYaWy0Qljg"
    "NIMk0HtoTLO63Y2TbHtxEhmBJGkc/73Ro6VyqaAhJcrV3QiKkhS14KCjFldm8oVgTFZlwR"
    "op9514qxbJe6Juwc4BJTwVriWJ4AGjmhWJjDsDIhH1mCbhsCMB8bFKlCKEDD++6EwvcQrD"
    "zYFJ6JtXQq7TOtWTCBVMaCPmfDxlqeCcQS3K0mNJsKDnLCXDcE4KHNrlGFP5m81Ng0gG8+"
    "YdMiC7ddMDWW2GAtosJMhdapLwLr5LNBLNZFvyuG4kDFwwkOJZSzwwn8QbPVxPX68dqUao"
    "59OvpB7N9I/du24NnBJvRx3O2Kj49twbRlGZswKz53pJ54w+okKlYmdCiyK2lZioHZpbRu"
    "WnfQ77rl/Hno3vR3/EuCvesdS1ona8OrkgbJD3nw/JCN54cEnjBvACNHZOw2H1IrqoPtN2"
    "VawM5p0PvqDm9o9RMb9CLsCnqgfEEikCPVaV8JFu35FDrVLVzo9vcNQUM8G9v05irufufm"
    "qJOwWnBz1IkydttleAVtK0lKbmIJg7IHM0Fj7xc8i1kLkmOlTkaDMMwpxoIYF7KNBPGDDH"
    "lsA2sYWiySHlT6NXphLy5E1G1CQdN1NOMnglwNO80qUKIWZg/oREuZnqKuCJg4ivfsBSp8"
    "xrOlrq8E2PqQOXEja4U3c2Ra8C1r+ZOgGxMKJbPtCm9kZqJ4a689AkQV9mF5ZTpEKplj+Q"
    "VWPmY0QBPq92Bu6JpTwIvrFSzd+de32nGdvyY6vx93XTwuNkrXkD31IV728pApfp4gTthM"
    "TCs7VuDgUAJPn47DGbITvbZ3fM1e9OoO8gcP3zaxe2ttqSdaIrTNHLbVx2HW5sjBSWDLDx"
    "jtfMBItg2DXbtaZFSGaQ5oEu7f9nfYiVbuyUCGkXGAcIt1N0zUkHl9aAsv6Jksvr/sYZcM"
    "8oaAfYBF1AOo1EmXNFqObPgF1PIeuNq73U7PG+2GkhSaABuKAzLJM5DtTRjuX10LGFvCf5"
    "Mg5jH/R475jwWjMZ90kV1OBnlDBAX3aHPHJ/doc8byAxZ7P2DhG7uLARel+kHuQeWnLKo8"
    "ZbEO7qLbEcESj3nW51rAOJDRmZaBY3YIReYGMjjNEEW7yNWLGScqmjNqK72DMfQwZlqASe"
    "TZzC3xJbGHOvd78+JfLUNXHaY5h5z+5mEUlYjb7DAKrCGSIjWyrR0bgmaG21di5PPHcKkg"
    "e4/22CdN2CNu3gNudEK7PXF41xag88aqjF0uD8jZEP9oVtROtys+OOcUkCzjteXZTQd3nt"
    "lUX7GUG7Hbk/osScGySmg5i+lVDs5cZXLmqjZPUO5tx/QDvUBpms867CpMnLLLfeUumygp"
    "v9MmCi2hT6ScWSdKyc06NbPX+etxCc7GSLkDg19axOcot6lzxnKb+sleWlQrCcWt6Qexpq"
    "e++nTYK4vqaz2v6Y1FHWwQedlKMQt7OWfbTMIoKFObZ3gkmhF4krqmkaRTxuPebkbfHUX5"
    "gn3l7cX55afLq/cfL6+giNOSTcqnLcudr5Vm23pZ+F3B101CJNzeG2iFMDUKgOgVbyaAlb"
    "zBAV+0Un2tvz4O+hlKWEASA3JMoYN/KUS2zgSVmNbf9YR1C4qs15E9eSKGLB4uFtvSsAqu"
    "0/Y0hxQv3/8PB2eGDg=="
)

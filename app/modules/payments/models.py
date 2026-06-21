from tortoise import fields,models



class VirtualAccount(models.Model):


    id=fields.UUIDField(pk=True)


    hospital=fields.ForeignKeyField(
        "models.Hospital"
    )


    patient=fields.ForeignKeyField(
        "models.Patient"
    )


    account_number=fields.CharField(
        20
    )


    bank_name=fields.CharField(
        100
    )


    status=fields.CharField(
        20,
        default="ACTIVE"
    )


    created_at=fields.DatetimeField(
        auto_now_add=True
    )




class Payment(models.Model):


    id=fields.UUIDField(pk=True)


    virtual_account=fields.ForeignKeyField(
        "models.VirtualAccount"
    )


    transaction_ref=fields.CharField(
        200,
        unique=True
    )


    amount=fields.DecimalField(
        max_digits=12,
        decimal_places=2
    )


    status=fields.CharField(
        20
    )

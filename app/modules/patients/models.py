from tortoise import fields,models



class Patient(models.Model):
    id=fields.UUIDField(pk=True)
    hospital=fields.ForeignKeyField(
        "models.Hospital"
    )
    name=fields.CharField(
        200
    )
    phone=fields.CharField(
        20
    )
    created_at=fields.DatetimeField(
        auto_now_add=True
    )
    updated_at=fields.DatetimeField(
        auto_now=True
    )
    ward = fields.CharField(
        max_length=20,
    )
   
    

    
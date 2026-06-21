from tortoise import fields,models



class Hospital(models.Model):

    id=fields.UUIDField(
        pk=True
    )


    name=fields.CharField(
        max_length=200
    )


    phone=fields.CharField(
        max_length=20
    )


    verified=fields.BooleanField(
        default=False
    )


    created_at=fields.DatetimeField(
        auto_now_add=True
    )
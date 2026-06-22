from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException, status


def verify_email_domain(email_address: str):
    try:
        email_info = validate_email(email_address, check_deliverability=True)
        domain = email_info.domain
        return domain, True

    except EmailNotValidError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(e),
        )
from app.modules.hospitals.schemas import HospitalTransactionRequest, BankAccountDetailsResponse, DoctorResponse
from app.modules.auth.service import AuthService
from logging import error
from fastapi import HTTPException, status
from fastapi import APIRouter, Depends, Form, Query
from typing import Annotated
from app.modules.auth.models import User
from app.modules.auth.service import auth_service, rbac
from app.modules.hospitals.models import Hospital, HospitalType, HospitalState, RecordManagement
from app.modules.hospitals.service import HospitalService
from app.modules.hospitals.schemas import HospitalRegister, HospitalUpdate, HospitalResponse, HospitalDetailResponse, NombaSetup, BalanceResponse, TransactionListResponse
from app.modules.team_members.models import TeamMember, TeamMemberStatus
from tortoise.expressions import Q

router = APIRouter(prefix="/hospitals", tags=["hospitals"])
hospital_service = HospitalService()
auth_service = AuthService()


@router.post("/register", response_model=HospitalResponse, status_code=201)
async def register(
    hospital_name: Annotated[str, Form()],
    email: Annotated[str, Form()],
    phone: Annotated[str, Form()],
    password: Annotated[str, Form()],
    admin_name: Annotated[str, Form()],
    hospital_type: Annotated[HospitalType, Form()],
    state: Annotated[HospitalState, Form()],
    record_management: Annotated[RecordManagement, Form()],
    address: Annotated[str | None, Form()] = None,
):
    data = HospitalRegister(
        hospital_name=hospital_name,
        email=email.lower().strip(),
        phone=phone,
        password=password,
        admin_name=admin_name,
        hospital_type=hospital_type,
        state=state,
        record_management=record_management,
        address=address,
    )
    return await hospital_service.register(data)



@router.post("/me/nomba-setup", response_model=HospitalResponse)
async def nomba_setup(data: NombaSetup):
    hospital = await Hospital.get_or_none(id=data.hospital_id)
    if hospital and hospital.nomba_onboarded:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hospital is already onboarded with nomba")
    if not hospital:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Hospital profile not found for ID!")
    return await hospital_service.setup_nomba(hospital, data)


@router.get("/me", response_model=HospitalDetailResponse)
async def me(current_user: User = Depends(auth_service.get_current_user)):
    hospital = await Hospital.filter(
        Q(user_id=current_user.id) |
        Q(team_members__user_id=current_user.id, team_members__status=TeamMemberStatus.ACCEPTED)
    ).first()

    if not hospital:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User is not associated with any hospital")
    try:
        bank_details = await hospital_service.get_bank_details(hospital)
    except Exception:
        bank_details = None
    return HospitalDetailResponse(
        **HospitalResponse.model_validate(hospital).model_dump(),
        bank_details=bank_details,
    )


@router.patch("/me", response_model=HospitalResponse)
async def update(data: HospitalUpdate, hospital: Hospital = Depends(rbac.require_hospital_admin)):
    return await hospital_service.update(hospital, data)


@router.get("/me/balance", response_model=BalanceResponse)
async def balance(hospital: Hospital = Depends(rbac.require_hospital_admin)):
    bal = await hospital_service.get_balance(hospital)
    return BalanceResponse(available_balance=bal)


@router.get("/me/bank-details", response_model=BankAccountDetailsResponse)
async def bank_details(hospital: Hospital = Depends(rbac.require_hospital_admin)):
    return await hospital_service.get_bank_details(hospital)


@router.get("/me/transactions", response_model=TransactionListResponse)
async def transactions(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    return await hospital_service.get_transactions(hospital, page, limit)


@router.get("/me/doctors", response_model=list[DoctorResponse])
async def doctors(current_user: User = Depends(auth_service.get_current_user)):
    hospital = await Hospital.filter(
        Q(user_id=current_user.id) |
        Q(team_members__user_id=current_user.id, team_members__status=TeamMemberStatus.ACCEPTED)
    ).first()

    if not hospital:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User is not associated with any hospital")
    return await hospital_service.get_doctors(hospital)

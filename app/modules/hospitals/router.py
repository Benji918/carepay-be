from app.modules.auth.router import AuthService
from fastapi import APIRouter, Depends, Query
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.hospitals.service import HospitalService
from app.modules.hospitals.schemas import HospitalRegister, HospitalUpdate, HospitalResponse, BalanceResponse, TransactionListResponse

router = APIRouter(prefix="/hospitals", tags=["hospitals"])
auth_service=AuthService()
hospital_service=HospitalService()

async def get_current_hospital(current_user: User = Depends(auth_service.get_current_user)) -> Hospital:
    return await hospital_service.get_by_user(current_user)


@router.post("/register", response_model=HospitalResponse, status_code=201)
async def register(data: HospitalRegister, current_user: User = Depends(auth_service.get_current_user)):
    return await hospital_service.register(current_user, data)


@router.get("/me", response_model=HospitalResponse)
async def me(hospital: Hospital = Depends(get_current_hospital)):
    return hospital


@router.patch("/me", response_model=HospitalResponse)
async def update(data: HospitalUpdate, hospital: Hospital = Depends(get_current_hospital)):
    return await hospital_service.update(hospital, data)


@router.get("/me/balance", response_model=BalanceResponse)
async def balance(hospital: Hospital = Depends(get_current_hospital)):
    bal = await hospital_service.get_balance(hospital)
    return BalanceResponse(available_balance=bal)


@router.get("/me/transactions", response_model=TransactionListResponse)
async def transactions(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(get_current_hospital),
):
    return await hospital_service.get_transactions(hospital, page, limit)

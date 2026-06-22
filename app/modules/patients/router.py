from fastapi import APIRouter, Depends, Query
from uuid import UUID
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.hospitals.service import HospitalService
from app.modules.patients.service import PatientService
from app.modules.patients.schemas import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    PatientListResponse,
    TransactionHistoryResponse,
    InvoiceListResponse,
)

router = APIRouter(prefix="/patients", tags=["patients"])

patient_service = PatientService()
hospital_service = HospitalService()
auth_service = AuthService()

async def get_current_hospital(current_user: User = Depends(auth_service.get_current_user)) -> Hospital:
    return await hospital_service.get_by_user(current_user)


@router.post("", response_model=PatientResponse, status_code=201)
async def create_patient(
    data: PatientCreate,
    hospital: Hospital = Depends(get_current_hospital),
):
    return await patient_service.create(hospital, data)


@router.get("", response_model=PatientListResponse)
async def list_patients(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(get_current_hospital),
):
    return await patient_service.list_patients(hospital, page, limit)


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: UUID,
    hospital: Hospital = Depends(get_current_hospital),
):
    return await patient_service.get_patient(hospital, patient_id)


@router.patch("/{patient_id}", response_model=PatientResponse)
async def update_patient(
    patient_id: UUID,
    data: PatientUpdate,
    hospital: Hospital = Depends(get_current_hospital),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.update_patient(patient, data)


@router.post("/{patient_id}/suspend", response_model=PatientResponse)
async def suspend_patient(
    patient_id: UUID,
    hospital: Hospital = Depends(get_current_hospital),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.suspend_patient(hospital, patient)


@router.get("/{patient_id}/transactions", response_model=TransactionHistoryResponse)
async def patient_transactions(
    patient_id: UUID,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(get_current_hospital),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.get_transactions(patient, page, limit)


@router.get("/{patient_id}/invoices", response_model=InvoiceListResponse)
async def patient_invoices(
    patient_id: UUID,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(get_current_hospital),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.get_invoices(patient, page, limit)

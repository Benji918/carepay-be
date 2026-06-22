from fastapi import APIRouter, Depends, Query
from uuid import UUID
from app.modules.auth.models import User
from app.modules.auth.service import AuthService, RBAC
from app.modules.hospitals.models import Hospital
from app.modules.patients.service import PatientService
from app.modules.patients.schemas import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    PatientCreateResponse,
    PatientListResponse,
    TransactionHistoryResponse,
    InvoiceListResponse,
)

router = APIRouter(prefix="/patients", tags=["patients"])
patient_service = PatientService()
auth_service = AuthService()
rbac = RBAC()

@router.post("", response_model=PatientCreateResponse, status_code=201)
async def create_patient(
    data: PatientCreate,
    current_user: User = Depends(auth_service.get_current_user)
):
    return await patient_service.create(current_user.hospital, data)


@router.get("", response_model=PatientListResponse)
async def list_patients(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
):
    return await patient_service.list_patients(current_user.hospital, page, limit)


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: UUID,
    current_user: User = Depends(auth_service.get_current_user),
):
    return await patient_service.get_patient(current_user.hospital, patient_id)


@router.patch("/{patient_id}", response_model=PatientResponse)
async def update_patient(
    patient_id: UUID,
    data: PatientUpdate,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.update_patient(patient, data)


@router.delete("/{patient_id}", status_code=204)
async def delete_patient(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    await patient_service.delete_patient(hospital, patient_id)


@router.post("/{patient_id}/suspend", response_model=PatientResponse)
async def suspend_patient(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.suspend_patient(hospital, patient)


@router.get("/{patient_id}/transactions", response_model=TransactionHistoryResponse)
async def patient_transactions(
    patient_id: UUID,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
):
    patient = await patient_service.get_patient(current_user.hospital, patient_id)
    return await patient_service.get_transactions(patient, page, limit)


@router.get("/{patient_id}/invoices", response_model=InvoiceListResponse)
async def patient_invoices(
    patient_id: UUID,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.get_invoices(patient, page, limit)

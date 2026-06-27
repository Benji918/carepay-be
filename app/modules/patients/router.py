from fastapi import APIRouter, Depends, Query
from uuid import UUID
from app.modules.auth.models import User
from app.modules.auth.service import AuthService, RBAC
from app.modules.hospitals.models import Hospital
from app.modules.patients.service import PatientService, WalkInPatientService
from app.modules.patients.schemas import (
    AdmissionPatientCreate,
    AdmissionPatientUpdate,
    AdmissionPatientResponse,
    AdmissionPatientCreateResponse,
    AdmissionPatientListResponse,
    TransactionHistoryResponse,
    InvoiceListResponse,
    WalkInPatientCreate,
    WalkInPatientResponse,
    WalkInPatientListResponse,
)

router = APIRouter(prefix="/patients", tags=["admission-patients"])
walkin_router = APIRouter(prefix="/patients/walk-in", tags=["walk-in"])
patient_service = PatientService()
walkin_service = WalkInPatientService()
auth_service = AuthService()
rbac = RBAC()

@router.post("", response_model=AdmissionPatientCreateResponse, status_code=201)
async def create_patient(
    data: AdmissionPatientCreate,
    current_user: User = Depends(auth_service.get_current_user)
):
    return await patient_service.create(current_user.hospital, data)


@router.get("", response_model=AdmissionPatientListResponse)
async def list_patients(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
):
    return await patient_service.list_patients(current_user.hospital, page, limit)


@router.get("/{patient_id}", response_model=AdmissionPatientResponse)
async def get_patient(
    patient_id: UUID,
    current_user: User = Depends(auth_service.get_current_user),
):
    return await patient_service.get_patient(current_user.hospital, patient_id)


@router.patch("/{patient_id}", response_model=AdmissionPatientResponse)
async def update_patient(
    patient_id: UUID,
    data: AdmissionPatientUpdate,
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


@router.post("/{patient_id}/suspend", response_model=AdmissionPatientResponse)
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


@walkin_router.post("", response_model=WalkInPatientResponse, status_code=201)
async def create_walk_in(
    data: WalkInPatientCreate,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    return await walkin_service.create(hospital, data)


@walkin_router.get("", response_model=WalkInPatientListResponse)
async def list_walk_ins(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    return await walkin_service.list(hospital, page, limit)


@walkin_router.get("/{patient_id}", response_model=WalkInPatientResponse)
async def get_walk_in(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    return await walkin_service.get(hospital, patient_id)


@walkin_router.delete("/{patient_id}", status_code=204)
async def delete_walk_in(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    await walkin_service.delete(hospital, patient_id)

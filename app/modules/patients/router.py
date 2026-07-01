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
    WalkInPatientCreate,
    WalkInPatientCreateResponse,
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
    current_user: User = Depends(auth_service.get_current_user),
):
    """Create an admission patient with a Nomba virtual account."""
    return await patient_service.create(current_user, data)


@router.get("", response_model=AdmissionPatientListResponse)
async def list_patients(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
):
    """List admission patients for the current hospital."""
    hospital = await current_user.hospital
    return await patient_service.list_patients(hospital, page, limit)


@router.get("/{patient_id}", response_model=AdmissionPatientResponse)
async def get_patient(
    patient_id: UUID,
    current_user: User = Depends(auth_service.get_current_user),
):
    """Get a single admission patient by ID."""
    hospital = await current_user.hospital
    return await patient_service.get_patient(hospital, patient_id)


@router.patch("/{patient_id}", response_model=AdmissionPatientResponse)
async def update_patient(
    patient_id: UUID,
    data: AdmissionPatientUpdate,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    """Update an admission patient's mutable fields."""
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.update_patient(patient, data)


@router.delete("/{patient_id}", status_code=204)
async def delete_patient(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    """Delete an admission patient record."""
    await patient_service.delete_patient(hospital, patient_id)


@router.post("/{patient_id}/suspend-virtual-account", response_model=AdmissionPatientResponse)
async def suspend_virtual_account(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    """Suspend the Nomba virtual account for an admission patient."""
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.suspend_patient(hospital, patient)


@router.get("/{patient_id}/transactions", response_model=TransactionHistoryResponse)
async def patient_transactions(
    patient_id: UUID,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
):
    """List transactions for an admission patient with pagination."""
    hospital = await current_user.hospital
    patient = await patient_service.get_patient(hospital, patient_id)
    return await patient_service.get_transactions(patient, page, limit)


@walkin_router.post("", response_model=WalkInPatientCreateResponse, status_code=201)
async def create_walk_in(
    data: WalkInPatientCreate,
    current_user: User = Depends(auth_service.get_current_user),
):
    """Create a walk-in patient with a Nomba virtual account."""
    hospital = await current_user.hospital
    return await walkin_service.create(current_user, hospital, data)


@walkin_router.get("", response_model=WalkInPatientListResponse)
async def list_walk_ins(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
):
    """List walk-in patients for the current hospital."""
    hospital = await current_user.hospital
    return await walkin_service.list(hospital, page, limit)


@walkin_router.get("/{patient_id}", response_model=WalkInPatientResponse)
async def get_walk_in(
    patient_id: UUID,
    current_user: User = Depends(auth_service.get_current_user),
):
    """Get a single walk-in patient by ID."""
    hospital = await current_user.hospital
    return await walkin_service.get(hospital, patient_id)


@walkin_router.delete("/{patient_id}", status_code=204)
async def delete_walk_in(
    patient_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    """Delete a walk-in patient record."""
    await walkin_service.delete(hospital, patient_id)

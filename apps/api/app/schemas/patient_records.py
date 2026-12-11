from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

HistoryKind = Literal[
    "condition", "allergy", "medication", "surgery", "family", "lifestyle", "vaccination"
]
HistorySeverity = Literal["mild", "moderate", "severe", "life_threatening", "unknown"]
MedicationStatus = Literal["current", "previous"]


class MedicalHistoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: HistoryKind
    name: str = Field(min_length=1, max_length=200)
    details: dict[str, Any] = Field(default_factory=dict)
    severity: HistorySeverity | None = None
    reaction: str | None = Field(default=None, min_length=1, max_length=500)
    medication_status: MedicationStatus | None = None
    dosage: str | None = Field(default=None, min_length=1, max_length=160)
    frequency: str | None = Field(default=None, min_length=1, max_length=160)
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_kind_fields(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValueError("end_date must not be earlier than start_date")
        allergy_fields = self.severity is not None or self.reaction is not None
        if self.kind == "allergy" and (self.severity is None or self.reaction is None):
            raise ValueError("Allergies require severity and reaction")
        if self.kind != "allergy" and allergy_fields:
            raise ValueError("Allergies require severity and reaction only")
        medication_fields = any(
            value is not None for value in (self.medication_status, self.dosage, self.frequency)
        )
        medication_complete = all(
            value is not None for value in (self.medication_status, self.dosage, self.frequency)
        )
        if self.kind == "medication" and not medication_complete:
            raise ValueError("Medications require status, dosage and frequency")
        if self.kind != "medication" and medication_fields:
            raise ValueError("Medications require status, dosage and frequency only")
        return self


class MedicalHistoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=200)
    details: dict[str, Any] | None = None
    severity: HistorySeverity | None = None
    reaction: str | None = Field(default=None, min_length=1, max_length=500)
    medication_status: MedicationStatus | None = None
    dosage: str | None = Field(default=None, min_length=1, max_length=160)
    frequency: str | None = Field(default=None, min_length=1, max_length=160)
    start_date: date | None = None
    end_date: date | None = None


class MedicalHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: HistoryKind
    name: str
    details: dict[str, Any]
    severity: HistorySeverity | None
    reaction: str | None
    medication_status: MedicationStatus | None
    dosage: str | None
    frequency: str | None
    start_date: date | None
    end_date: date | None
    recorded_by: UUID
    provenance: str
    source_reference: str | None
    source_appointment_id: UUID | None
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class MedicalHistoryPage(BaseModel):
    items: list[MedicalHistoryResponse]
    page: int
    page_size: int
    total: int


class PatientDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    appointment_id: UUID | None
    title: str
    category: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    processing_status: str
    uploaded_at: datetime


class PatientDocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=64)


class PatientDocumentPage(BaseModel):
    items: list[PatientDocumentResponse]
    page: int
    page_size: int
    total: int


class TimelineEvent(BaseModel):
    id: str
    event_type: Literal["appointment", "history", "document", "consultation"]
    occurred_at: datetime
    title: str
    summary: str | None = None
    status: str | None = None


class PatientTimeline(BaseModel):
    items: list[TimelineEvent]
    limit: int


class ConsultationHistoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason_for_visit: str = Field(min_length=1, max_length=5000)
    summary: str | None = Field(default=None, max_length=10000)
    consulted_at: datetime | None = None


class ConsultationHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    appointment_id: UUID
    patient_id: UUID
    doctor_id: UUID
    consulted_at: datetime
    reason_for_visit: str
    summary: str | None
    recorded_by: UUID
    provenance: str
    created_at: datetime
    updated_at: datetime


class ConsultationHistoryPage(BaseModel):
    items: list[ConsultationHistoryResponse]
    page: int
    page_size: int
    total: int


class PatientMedicalProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    full_name: str
    dob: date | None
    gender: str | None
    phone: str | None
    city: str | None
    blood_group: str | None
    emergency_contact: str | None


class MedicalHistoryOverview(BaseModel):
    profile: PatientMedicalProfile
    active_counts: dict[HistoryKind, int]

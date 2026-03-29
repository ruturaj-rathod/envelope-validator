from datetime import date
from pydantic import BaseModel, Field, model_validator, field_validator
from typing import Any, Literal, Optional


class Tenant(BaseModel):
    id: str
    name: str


class DocumentMeta(BaseModel):
    type: str
    filename: str
    page_count: int


class ExtractedField(BaseModel):
    value: Optional[Any] = None
    confidence: float = Field(..., ge=0.0, le=1.0)


class Extraction(BaseModel):
    shipment_id: Optional[ExtractedField] = None
    ship_date: Optional[ExtractedField] = None
    recipient_name: Optional[ExtractedField] = None
    commodity_code: Optional[ExtractedField] = None
    commodity_desc: Optional[ExtractedField] = None

    @model_validator(mode="after")
    def required_fields_present(self) -> "Extraction":
        missing: list[str] = []

        if self.shipment_id is None or self.shipment_id.value is None:
            missing.append("shipment_id")

        if self.recipient_name is None or self.recipient_name.value is None:
            missing.append("recipient_name")

        code_ok = (
            self.commodity_code is not None and self.commodity_code.value is not None
        )
        desc_ok = (
            self.commodity_desc is not None and self.commodity_desc.value is not None
        )
        if not code_ok and not desc_ok:
            missing.append("commodity_code/commodity_desc")

        if missing:
            raise ValueError(
                {
                    "type": "missing_required_fields",
                    "fields": missing,
                    "message": "Required extraction fields are absent or null",
                }
            )
        return self

    @field_validator("ship_date", mode="after")
    @classmethod
    def ship_date_parseable(
        cls, field: Optional[ExtractedField]
    ) -> Optional[ExtractedField]:
        if field is None or field.value is None:
            return field
        raw = field.value
        if isinstance(raw, date):
            return field
        try:
            date.fromisoformat(str(raw))
        except (ValueError, TypeError):
            raise ValueError(
                {
                    "type": "invalid_date_format",
                    "field": "ship_date",
                    "message": f"ship_date value '{raw}' is not a valid ISO date (YYYY-MM-DD)",
                }
            )
        return field


class ProcessingInstructions(BaseModel):
    workflow: str
    confidence_threshold: float = Field(..., ge=0.0, le=1.0)
    hitl_on_failure: bool


class ValidationResult(BaseModel):
    passed: bool
    failed_fields: dict[str, list[str]] = {}


class DecisionResult(BaseModel):
    route: str  # "auto_approve" | "hitl_review" | "rejected"
    failed_fields: list[str] = []


class AuditEntry(BaseModel):
    timestamp: str
    service: str = "envelope-validator"
    action: str = "validate_envelope"
    envelope_id: str
    result: str  # "pass" | "fail"
    details: dict[str, Any] = {}


class MatchResult(BaseModel):
    matched_code: Optional[str] = None
    match_confidence: float = Field(0.0, ge=0.0, le=1.0)
    rationale: str = ""
    fallback_used: bool = False
    source: Literal["catalog_exact", "llm_match", "no_match"] = "no_match"


class Envelope(BaseModel):
    envelope_id: str
    schema_version: str
    tenant: Tenant
    document: DocumentMeta
    extraction: Extraction
    processing_instructions: ProcessingInstructions
    validation_results: Optional[ValidationResult] = None
    matching_results: Optional[MatchResult] = None
    decision: Optional[DecisionResult] = None
    audit: list[AuditEntry] = []

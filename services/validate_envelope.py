from datetime import date, datetime, timezone
from typing import Any

from schema.envelope import (
    AuditEntry,
    DecisionResult,
    Envelope,
    ValidationResult,
)


def _parse_ship_date(raw: Any) -> date:
    """Convert raw ship_date value to a Python date. Schema already guarantees
    it is either a date object or a valid ISO string."""
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    return date.fromisoformat(str(raw))


def validate_and_enrich(
    envelope: Envelope,
    action: str = "validate_envelope",
    service_name: str = "envelope-validator",
) -> Envelope:
    """
    Run all business rules against *envelope*, then mutate it in-place
    to add validation_results, decision, and a new audit entry.
    """

    threshold = envelope.processing_instructions.confidence_threshold
    extraction = envelope.extraction
    failed_fields: dict[str, list[str]] = {}

    def fail(field: str, reason: str) -> None:
        failed_fields.setdefault(field, []).append(reason)

    confidence_map: dict[str, Any] = {
        "shipment_id": extraction.shipment_id,
        "ship_date": extraction.ship_date,
        "recipient_name": extraction.recipient_name,
        "commodity_code": extraction.commodity_code,
        "commodity_desc": extraction.commodity_desc,
    }

    # Check confidence thresholds
    for field_name, field_obj in confidence_map.items():
        if field_obj is not None and field_obj.value is not None:
            if field_obj.confidence < threshold:
                fail(
                    field_name,
                    f"Confidence {field_obj.confidence:.2f} is below "
                    f"threshold {threshold:.2f}",
                )

    # Check ship_date is not in the future and not too older than 365 days
    if extraction.ship_date is not None and extraction.ship_date.value is not None:
        parsed_date = _parse_ship_date(extraction.ship_date.value)
        today = date.today()

        if parsed_date > today:
            fail("ship_date", "ship_date must not be in the future")

        age_days = (today - parsed_date).days
        if age_days > 365:
            fail(
                "ship_date",
                f"ship_date is {age_days} days old — must not exceed 365 days",
            )

    passed = not failed_fields

    if passed:
        route = "auto_approve"
    elif envelope.processing_instructions.hitl_on_failure:
        route = "hitl_review"
    else:
        route = "rejected"

    envelope.validation_results = ValidationResult(
        passed=passed,
        failed_fields=failed_fields,
    )

    envelope.decision = DecisionResult(
        route=route,
        failed_fields=list(failed_fields.keys()),
    )

    audit_entry = AuditEntry(
        timestamp=datetime.now(timezone.utc).isoformat(),
        service=service_name,
        action=action,
        envelope_id=envelope.envelope_id,
        result="pass" if passed else "fail",
        details={
            "route": route,
            "confidence_threshold": threshold,
            "failed_fields": failed_fields,
        },
    )
    envelope.audit.append(audit_entry)

    return envelope

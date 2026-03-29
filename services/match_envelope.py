from datetime import datetime, timezone
from typing import Any
import httpx
import json
import logging

from core.config import settings
from mock.commodity_catalog import catalog_as_text, CATALOG
from schema.envelope import Envelope, MatchResult, DecisionResult, AuditEntry
from utils.prompt import COMMODITY_MATCH_PROMPT

logger = logging.getLogger(__name__)


def _build_user_prompt(commodity_desc: str) -> str:
    return (
        f'Commodity description to classify:\n"{commodity_desc}"\n\n'
        f"{catalog_as_text()}\n\n"
        "Return the JSON object now."
    )


async def _call_llm(commodity_desc: str) -> MatchResult:
    payload = {
        "systemInstruction": {"parts": [{"text": COMMODITY_MATCH_PROMPT}]},
        "contents": [
            {"role": "user", "parts": [{"text": _build_user_prompt(commodity_desc)}]}
        ],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 300,
        },
    }

    url = settings.LLM_API
    headers = {
        "x-goog-api-key": settings.LLM_API_KEY,
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()

    raw_text: str = response.json()["candidates"][0]["content"]["parts"][0]["text"]

    # Strip accidental markdown fences before parsing
    clean = (
        raw_text.strip()
        .removeprefix("```json")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
    )
    data: dict[str, Any] = json.loads(clean)

    return MatchResult(
        matched_code=data.get("matched_code"),
        match_confidence=float(data.get("match_confidence", 0.0)),
        rationale=data.get("rationale", ""),
        fallback_used=False,
        source=data.get("source", "llm_match"),
    )


def _mock_match(commodity_desc: str) -> MatchResult:
    """
    Deterministic keyword-based matcher against the in-memory catalog.
    Returns a MatchResult with fallback_used=True so callers know this
    was not an LLM response.
    """
    desc_lower = commodity_desc.lower()
    best_record = None
    best_score = 0

    for record in CATALOG:
        # Score = number of meaningful words from the catalog description
        # found in the incoming description.
        catalog_words = {
            w
            for w in record.description.lower().split()
            if len(w) > 3  # skip short stop-words
        }
        hits = sum(1 for w in catalog_words if w in desc_lower)
        if hits > best_score:
            best_score = hits
            best_record = record

    if best_record and best_score >= 2:
        confidence = min(0.5 + best_score * 0.05, 0.85)
        return MatchResult(
            matched_code=best_record.hs_code,
            match_confidence=round(confidence, 2),
            rationale=(
                f"Mock keyword match: {best_score} overlapping terms with "
                f"catalog entry '{best_record.description[:60]}…'"
            ),
            fallback_used=True,
            source="llm_match",
        )

    return MatchResult(
        matched_code=None,
        match_confidence=0.0,
        rationale="Mock matcher: no catalog entry with sufficient keyword overlap.",
        fallback_used=True,
        source="no_match",
    )


async def _resolve_match(commodity_desc: str) -> tuple[MatchResult, str]:
    """
    Tries the real LLM when llm_api is set, otherwise uses the mock.
    """
    if settings.LLM_API and settings.LLM_API_KEY:
        try:
            result = await _call_llm(commodity_desc)
            return result, "llm_call_success"
        except httpx.TimeoutException:
            logger.warning("LLM call timed out after %ss", settings.LLM_TIMEOUT)
            audit_note = "llm_timeout"
        except httpx.HTTPStatusError as exc:
            print("LLM HTTP error:", exc.response.status_code, exc.response.text)
            logger.warning("LLM HTTP error %s", exc.response.status_code)
            audit_note = f"llm_http_error_{exc.response.status_code}"
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.warning("LLM response unparseable: %s", exc)
            audit_note = "llm_parse_error"
        except Exception as exc:
            logger.warning("Unexpected LLM error: %s", exc)
            audit_note = "llm_unexpected_error"

        # no_match degradation result
        return (
            MatchResult(
                matched_code=None,
                match_confidence=0.0,
                rationale="LLM call failed; no match could be determined.",
                fallback_used=False,
                source="no_match",
            ),
            audit_note,
        )

    # No LLM configured
    result = _mock_match(commodity_desc)

    return result, "mock_match_used"


async def match_and_enrich(
    envelope: Envelope,
    action: str = "commodity_match",
    service_name: str | None = None,
) -> Envelope:
    """
    Attempt commodity-code matching via LLM (or mock)
    """
    _service = service_name or settings.SERVICE_NAME
    threshold = envelope.processing_instructions.confidence_threshold
    extraction = envelope.extraction

    # Guard: only run matching when commodity_code confidence is low
    code_field = extraction.commodity_code
    if code_field is not None and code_field.confidence >= threshold:
        envelope.matching_results = MatchResult(
            matched_code=code_field.value,
            match_confidence=code_field.confidence,
            rationale="commodity_code confidence met threshold; matching not required.",
            fallback_used=False,
            source="catalog_exact",
        ).model_dump()
        return envelope

    # Resolve commodity description
    desc_field = extraction.commodity_desc
    commodity_desc: str = (
        str(desc_field.value)
        if desc_field is not None and desc_field.value is not None
        else ""
    )

    if not commodity_desc:
        # Nothing to match against
        match_result = MatchResult(
            matched_code=None,
            match_confidence=0.0,
            rationale="No commodity_desc available for matching.",
            fallback_used=False,
            source="no_match",
        )
        audit_note = "no_description_available"
    else:
        match_result, audit_note = await _resolve_match(commodity_desc)

    # Append match result to matching_results
    envelope.matching_results = match_result.model_dump()

    # Override decision route when match confidence is below the threshold
    LOW_MATCH_THRESHOLD = settings.COMMODITY_MATCH_THRESHOLD
    prior_route = envelope.decision.route if envelope.decision else "unknown"

    if match_result.match_confidence < LOW_MATCH_THRESHOLD:
        envelope.decision = DecisionResult(
            route="hitl_review",
            failed_fields=(
                list(envelope.decision.failed_fields) if envelope.decision else []
            )
            + ["commodity_code_match_confidence"],
        )
        route_override = True
    else:
        route_override = False

    audit_entry = AuditEntry(
        timestamp=datetime.now(timezone.utc).isoformat(),
        service=_service,
        action=action,
        envelope_id=envelope.envelope_id,
        result="pass" if match_result.source != "no_match" else "fail",
        details={
            "llm_backend": (
                "groq"
                if (settings.LLM_API and "groq" in (settings.LLM_API or ""))
                else ("custom_llm" if settings.LLM_API else "mock")
            ),
            "audit_note": audit_note,
            "matched_code": match_result.matched_code,
            "match_confidence": match_result.match_confidence,
            "source": match_result.source,
            "fallback_used": match_result.fallback_used,
            "route_overridden": route_override,
            "prior_route": prior_route,
            "new_route": envelope.decision.route if envelope.decision else prior_route,
        },
    )
    envelope.audit.append(audit_entry)

    return envelope

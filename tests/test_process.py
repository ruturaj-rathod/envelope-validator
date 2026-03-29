from fastapi.testclient import TestClient
import copy

import main

client = TestClient(main.app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200


BASE: dict = {
    "envelope_id": "env_20260324_08841",
    "schema_version": "envelope_v1",
    "tenant": {"id": "sample_logistics", "name": "Sample Logistics Inc."},
    "document": {
        "type": "shipping_manifest",
        "filename": "manifest_20260324_08841.pdf",
        "page_count": 3,
    },
    "extraction": {
        "shipment_id": {"value": "SHP-2026-08841", "confidence": 0.94},
        "ship_date": {"value": "2026-03-20", "confidence": 0.89},
        "recipient_name": {"value": "Johansson & Bäckström AB", "confidence": 0.71},
        "commodity_code": {"value": "8471.30.0100", "confidence": 0.78},
        "commodity_desc": {
            "value": "portable digital automatic data processing machine under 10kg",
            "confidence": 0.96,
        },
    },
    "processing_instructions": {
        "workflow": "manifest_v1",
        "confidence_threshold": 0.80,
        "hitl_on_failure": True,
    },
    "validation_results": None,
    "matching_results": None,
    "decision": None,
    "audit": [],
}


def _envelope(**extraction_overrides) -> dict:
    """
    Return a deep copy of BASE with selective extraction field overrides.

    Usage:
        _envelope(recipient_name={"value": "Acme", "confidence": 0.95})
    """
    env = copy.deepcopy(BASE)
    env["extraction"].update(extraction_overrides)
    return env


class TestHappyPath:
    """
    Raise both low-confidence fields above 0.80 so every extraction field
    passes the threshold check.  No LLM call should be triggered.
    """

    endpoint = "/api/process"

    def _body(self) -> dict:
        return _envelope(
            recipient_name={"value": "John AB", "confidence": 0.85},
            commodity_code={"value": "8471.30.0100", "confidence": 0.83},
        )

    def test_returns_200(self):
        resp = client.post(self.endpoint, json=self._body())
        assert resp.status_code == 200

    def test_route_is_auto_approve(self):
        resp = client.post(self.endpoint, json=self._body())
        assert resp.json()["decision"]["route"] == "auto_approve"

    def test_validation_results_passed(self):
        resp = client.post(self.endpoint, json=self._body())
        assert resp.json()["validation_results"]["passed"] is True

    def test_no_failed_fields(self):
        resp = client.post(self.endpoint, json=self._body())
        assert resp.json()["decision"]["failed_fields"] == []

    def test_audit_entry_appended(self):
        resp = client.post(self.endpoint, json=self._body())
        assert len(resp.json()["audit"]) >= 1

    def test_matching_results_none_when_not_triggered(self):
        """
        commodity_code is above threshold
        match path, so matching_results stays None.
        """
        resp = client.post(self.endpoint, json=self._body())
        # matching_results is only populated when the LLM call
        assert resp.json()["matching_results"] is None


class TestLowConfidenceRecipientName:
    """
    Keep recipient_name.confidence = 0.71 (below 0.80).
    Raise commodity_code above threshold so the LLM branch is NOT entered.
    Expected: validate step fails → decision.route = 'hitl_review'.
    """

    endpoint = "/api/process"

    def _body(self) -> dict:
        return _envelope(
            commodity_code={"value": "8471.30.0100", "confidence": 0.83},
        )

    def test_returns_200(self):
        """
        /process always returns 200 — failures are encoded in decision.route,
        not in the HTTP status code (unlike /validate which returns 422).
        """
        resp = client.post(self.endpoint, json=self._body())
        assert resp.status_code == 200

    def test_route_is_hitl_review(self):
        resp = client.post(self.endpoint, json=self._body())
        assert resp.json()["decision"]["route"] == "hitl_review"

    def test_recipient_name_in_failed_fields(self):
        resp = client.post(self.endpoint, json=self._body())
        assert "recipient_name" in resp.json()["decision"]["failed_fields"]

    def test_validation_results_not_passed(self):
        resp = client.post(self.endpoint, json=self._body())
        assert resp.json()["validation_results"]["passed"] is False

    def test_matching_results_not_triggered(self):
        """commodity_code is fine → LLM branch must not run."""
        resp = client.post(self.endpoint, json=self._body())
        assert resp.json()["matching_results"] is None


class TestInvalidEnvelope:
    """
    Pydantic schema validation runs before any service code.
    A structurally invalid body must always return 422
    """

    endpoint = "/api/process"

    def test_null_shipment_id_returns_422(self):
        body = _envelope(shipment_id={"value": None, "confidence": 0.94})
        resp = client.post(self.endpoint, json=body)
        assert resp.status_code == 422

    def test_null_recipient_name_value_returns_422(self):
        body = _envelope(recipient_name={"value": None, "confidence": 0.71})
        resp = client.post(self.endpoint, json=body)
        assert resp.status_code == 422

    def test_both_commodity_fields_null_returns_422(self):
        body = _envelope(
            commodity_code={"value": None, "confidence": 0.50},
            commodity_desc={"value": None, "confidence": 0.50},
        )
        resp = client.post(self.endpoint, json=body)
        assert resp.status_code == 422

    def test_422_body_has_detail_list(self):
        body = _envelope(shipment_id={"value": None, "confidence": 0.94})
        resp = client.post(self.endpoint, json=body)
        assert "detail" in resp.json()
        assert isinstance(resp.json()["detail"], list)

    def test_completely_empty_body_returns_422(self):
        resp = client.post(self.endpoint, json={})
        assert resp.status_code == 422

    def test_malformed_json_returns_422_not_500(self):
        resp = client.post(
            self.endpoint,
            content=b"not json {{{{",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422

    def test_invalid_confidence_over_1_returns_422(self):
        body = _envelope(shipment_id={"value": "SHP-001", "confidence": 1.5})
        resp = client.post(self.endpoint, json=body)
        assert resp.status_code == 422

    def test_invalid_ship_date_format_returns_422(self):
        body = copy.deepcopy(BASE)
        body["extraction"]["ship_date"] = {"value": "20-03-2026", "confidence": 0.89}
        resp = client.post(self.endpoint, json=body)
        assert resp.status_code == 422

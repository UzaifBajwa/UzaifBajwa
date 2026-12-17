"""Offline tests: a fake client stands in for the API, so no key or cost needed."""

import json
from types import SimpleNamespace

import pytest

import triage as t

VALID = {
    "title": "Checkout page goes blank after clicking Pay",
    "summary": "Paying for the annual plan shows a white page.",
    "severity": "blocker",
    "severity_reason": "Customers cannot pay; revenue loss.",
    "component": "checkout",
    "environment": {"platform": "unknown", "browser": "Chrome (latest)", "app_version": "unknown"},
    "steps_to_reproduce": ["Select annual plan", "Click Pay"],
    "expected_result": "Payment completes",
    "actual_result": "Page goes white",
    "secondary_issues": ["Coupon field renders oddly on mobile"],
    "missing_info": ["App version", "Console errors"],
    "confidence": "medium",
}


class FakeClient:
    def __init__(self, text=None, stop_reason="end_turn"):
        self.calls = []
        content = [SimpleNamespace(type="text", text=text)] if text is not None else []
        self._response = SimpleNamespace(stop_reason=stop_reason, content=content)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._response


def test_parses_valid_response():
    result = t.triage("checkout broken", FakeClient(json.dumps(VALID)))
    assert result.severity == "blocker"
    assert result.secondary_issues == ["Coupon field renders oddly on mobile"]


def test_request_shape():
    client = FakeClient(json.dumps(VALID))
    t.triage("checkout broken", client)
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"]["format"]["schema"] is t.TRIAGE_SCHEMA
    assert call["fallbacks"] == "default"
    assert "<bug_report>\ncheckout broken\n</bug_report>" in call["messages"][0]["content"]


def test_schema_and_model_agree():
    assert set(t.TRIAGE_SCHEMA["required"]) == set(t.BugTriage.model_fields)


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_bad_stop_reasons_raise(stop_reason):
    with pytest.raises(t.TriageError):
        t.triage("x", FakeClient(json.dumps(VALID), stop_reason=stop_reason))


def test_empty_report_raises_without_calling_api():
    client = FakeClient(json.dumps(VALID))
    with pytest.raises(t.TriageError):
        t.triage("   ", client)
    assert client.calls == []


def test_invalid_severity_rejected():
    bad = {**VALID, "severity": "urgent"}
    with pytest.raises(Exception):
        t.triage("x", FakeClient(json.dumps(bad)))

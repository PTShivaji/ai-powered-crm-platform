"""Live LLM integration tests.

These exercise the real `LLMClient` (timeouts, request parameters, error mapping) with the
Anthropic SDK's network call replaced by a stub, so no API key or network is needed. The
real-API connectivity check lives in scripts/verify_live_ai.py and is run manually.
"""

from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.core.config import Settings, get_settings
from app.services import ai_service
from app.services.ai_client import AIServiceError, LLMClient
from app.services.pii import redact

FAQ_TEXT = """What are your support hours?
Support is available Monday to Friday, 9am to 5pm.
"""

_REQ = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def _resp(status: int) -> httpx2.Response:
    return httpx2.Response(status, request=_REQ)


def _message(text: str, stop_reason: str = "end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])


class StubMessages:
    """Replaces client.beta.messages; records every request."""

    def __init__(self, reply="Live answer.", error: Exception | None = None, stop_reason="end_turn"):
        self.reply, self.error, self.stop_reason = reply, error, stop_reason
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        reply = self.reply(kwargs) if callable(self.reply) else self.reply
        return _message(reply, self.stop_reason)

    @property
    def prompts(self) -> list[str]:
        return [c["messages"][0]["content"] for c in self.calls]


def _live_client(**overrides) -> LLMClient:
    settings = Settings(anthropic_api_key="sk-ant-test-key-not-real", **overrides)
    return LLMClient(settings)


@pytest.fixture
def live_llm(monkeypatch):
    """Install a real LLMClient whose SDK network call is stubbed."""

    def _install(**stub_kwargs) -> StubMessages:
        llm = _live_client()
        stub = StubMessages(**stub_kwargs)
        monkeypatch.setattr(llm._client.beta, "messages", stub)
        monkeypatch.setattr(ai_service, "get_llm", lambda: llm)
        return stub

    return _install


# ---------------------------------------------------------------- configuration


def test_missing_or_placeholder_key_means_demo_mode():
    assert Settings(anthropic_api_key=None).ai_live is False
    assert Settings(anthropic_api_key="   ").ai_live is False
    assert Settings(anthropic_api_key="your-anthropic-api-key-here").ai_live is False
    assert Settings(anthropic_api_key="sk-ant-real-looking").ai_live is True
    assert LLMClient(Settings(anthropic_api_key=None)).live is False


def test_api_key_is_never_exposed_in_settings_repr_or_status(client, rep_headers, monkeypatch):
    s = Settings(anthropic_api_key="sk-ant-super-secret-value")
    assert "super-secret" not in repr(s)
    llm = LLMClient(s)
    monkeypatch.setattr(ai_service, "get_llm", lambda: llm)
    body = client.get("/api/ai/status", headers=rep_headers).text
    assert "super-secret" not in body and "sk-ant" not in body


def test_client_is_configured_with_timeouts_and_bounded_retries():
    llm = _live_client(ai_timeout_seconds=12, ai_connect_timeout_seconds=3, ai_max_retries=1)
    assert llm._client.max_retries == 1
    assert llm._client.timeout.read == 12
    assert llm._client.timeout.connect == 3


def test_request_uses_configured_model_effort_and_fallbacks():
    llm = _live_client(ai_model="claude-opus-5-5", ai_effort="medium")
    stub = StubMessages()
    llm._client.beta.messages = stub
    assert llm.complete("system", "prompt") == "Live answer."
    call = stub.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"] == {"effort": "medium"}
    assert call["fallbacks"] == "default"
    assert call["max_tokens"] == get_settings().ai_max_output_tokens
    assert "temperature" not in call and "thinking" not in call


# ---------------------------------------------------------------- error mapping


@pytest.mark.parametrize(
    ("error", "status", "message"),
    [
        (anthropic.APITimeoutError(request=_REQ), 504, "timed out"),
        (anthropic.APIConnectionError(request=_REQ), 503, "Could not reach"),
        (anthropic.AuthenticationError("bad key", response=_resp(401), body=None), 503, "authentication failed"),
        (anthropic.PermissionDeniedError("denied", response=_resp(403), body=None), 503, "not permitted"),
        (anthropic.NotFoundError("no model", response=_resp(404), body=None), 503, "model is not available"),
        (anthropic.RateLimitError("slow down", response=_resp(429), body=None), 503, "rate limit"),
        (anthropic.BadRequestError("bad", response=_resp(400), body=None), 502, "rejected the request"),
        (anthropic.InternalServerError("boom", response=_resp(500), body=None), 503, "temporarily unavailable"),
    ],
)
def test_provider_errors_map_to_safe_errors(error, status, message):
    llm = _live_client()
    llm._client.beta.messages = StubMessages(error=error)
    with pytest.raises(AIServiceError) as info:
        llm.complete("s", "p")
    assert info.value.status_code == status
    assert message in str(info.value)
    assert "sk-ant" not in str(info.value)


def test_refusal_and_empty_responses_are_errors():
    llm = _live_client()
    llm._client.beta.messages = StubMessages(reply="", stop_reason="refusal")
    with pytest.raises(AIServiceError, match="declined"):
        llm.complete("s", "p")
    llm._client.beta.messages = StubMessages(reply="   ")
    with pytest.raises(AIServiceError, match="empty"):
        llm.complete("s", "p")


# ---------------------------------------------------------------- successful live responses per feature


def test_live_customer_summary(client, rep_headers, make_customer, live_llm):
    stub = live_llm(reply="Ada is a strategic account.")
    c = make_customer(name="Ada Lovelace", company="Analytical Engines")
    body = client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers).json()
    assert body == {"customer_id": c["id"], "summary": "Ada is a strategic account.", "mode": "live", "fallback_reason": None}
    assert "Analytical Engines" in stub.prompts[0]


def test_live_follow_up_email(client, rep_headers, make_customer, live_llm):
    live_llm(reply="Subject: Next steps\n\nHi Ada,\n\nThanks for your time.\n\nBest,\nRep")
    c = make_customer(name="Ada Lovelace")
    body = client.post(
        "/api/ai/follow-up-email", json={"customer_id": c["id"], "tone": "friendly", "purpose": "Renewal"}, headers=rep_headers
    ).json()
    assert body["mode"] == "live"
    assert body["subject"] == "Next steps"
    assert body["body"].startswith("Hi Ada,")


@pytest.mark.parametrize(
    ("task", "question", "expected_instruction"),
    [
        ("question", "What deals are open?", "Question: What deals are open?"),
        ("next_actions", "", "Suggest the 3-5 most valuable next actions"),
        ("interaction_summary", "", "Summarize this customer's interaction history"),
    ],
)
def test_live_assistant_tasks(client, rep_headers, make_customer, live_llm, task, question, expected_instruction):
    stub = live_llm(reply="Grounded live answer.")
    c = make_customer()
    r = client.post(
        "/api/ai/assistant", json={"customer_id": c["id"], "task": task, "question": question}, headers=rep_headers
    )
    assert r.status_code == 200
    assert r.json()["mode"] == "live"
    assert r.json()["answer"] == "Grounded live answer."
    assert expected_instruction in stub.prompts[0]
    assert "<crm_data>" in stub.prompts[0]


def test_live_assistant_without_customer_uses_aggregates_only(client, rep_headers, make_customer, live_llm):
    stub = live_llm(reply="Pipeline looks healthy.")
    make_customer(name="Secret Person", email="secret.person@example.com")
    r = client.post("/api/ai/assistant", json={"question": "How is the pipeline?"}, headers=rep_headers)
    assert r.json()["mode"] == "live"
    assert "<crm_overview>" in stub.prompts[0]
    assert "Secret Person" not in stub.prompts[0]


def test_live_faq_answer_is_grounded_and_keeps_sources(client, admin_headers, rep_headers, live_llm):
    client.post("/api/faq/documents/text", json={"title": "Support FAQ", "content": FAQ_TEXT}, headers=admin_headers)
    stub = live_llm(reply="Support is available Monday to Friday, 9am to 5pm [1].")
    body = client.post("/api/ai/faq-query", json={"question": "When is support available?"}, headers=rep_headers).json()
    assert body["mode"] == "live" and body["found"] is True
    assert body["sources"][0]["document_title"] == "Support FAQ"
    prompt = stub.prompts[0]
    assert "<faq_sources>" in prompt and "Monday to Friday" in prompt
    assert "using only the FAQ sources" in prompt


def test_faq_without_relevant_passages_never_calls_llm(client, admin_headers, rep_headers, live_llm):
    client.post("/api/faq/documents/text", json={"title": "Support FAQ", "content": FAQ_TEXT}, headers=admin_headers)
    stub = live_llm(reply="I know everything about pizza.")
    body = client.post("/api/ai/faq-query", json={"question": "Do you sell pizza?"}, headers=rep_headers).json()
    assert body["found"] is False
    assert stub.calls == []


# ---------------------------------------------------------------- provider failures -> labeled fallback


@pytest.mark.parametrize(
    "error",
    [anthropic.APITimeoutError(request=_REQ), anthropic.APIConnectionError(request=_REQ),
     anthropic.InternalServerError("boom", response=_resp(500), body=None)],
)
def test_provider_failure_falls_back_to_labeled_demo_for_every_feature(client, admin_headers, rep_headers, make_customer, live_llm, error):
    live_llm(error=error)
    c = make_customer()
    client.post("/api/faq/documents/text", json={"title": "Support FAQ", "content": FAQ_TEXT}, headers=admin_headers)
    responses = [
        client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers),
        client.post("/api/ai/follow-up-email", json={"customer_id": c["id"]}, headers=rep_headers),
        client.post("/api/ai/assistant", json={"customer_id": c["id"], "task": "next_actions"}, headers=rep_headers),
        client.post("/api/ai/assistant", json={"customer_id": c["id"], "task": "interaction_summary"}, headers=rep_headers),
        client.post("/api/ai/assistant", json={"customer_id": c["id"], "question": "Any risks?"}, headers=rep_headers),
        client.post("/api/ai/faq-query", json={"question": "When is support available?"}, headers=rep_headers),
    ]
    for r in responses:
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["mode"] == "demo"
        assert body["fallback_reason"].startswith("Live AI unavailable:")


def test_no_key_means_demo_without_fallback_reason(client, rep_headers, make_customer):
    c = make_customer()
    body = client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers).json()
    assert body["mode"] == "demo"
    assert body["fallback_reason"] is None
    assert client.get("/api/ai/status", headers=rep_headers).json()["mode"] == "demo"


# ---------------------------------------------------------------- PII protection


def test_redact_removes_contact_details_and_secrets():
    text = (
        "Call Jane on +1 (415) 555-0101 or 020 7946 0011, email jane.doe@acme.com. "
        "password: hunter2, api_key=sk-ant-abcdef123456, card 4111 1111 1111 1111. "
        "Deal closes 2026-12-05 at $48,000."
    )
    out = redact(text)
    for leaked in ("555-0101", "7946 0011", "jane.doe@acme.com", "hunter2", "sk-ant-abcdef", "4111 1111"):
        assert leaked not in out, leaked
    assert "[phone]" in out and "[email]" in out and "password: [redacted]" in out
    # business data is preserved
    assert "2026-12-05" in out and "$48,000" in out


def test_live_prompts_exclude_customer_pii(client, admin_headers, rep_headers, make_customer, live_llm, admin_user):
    stub = live_llm(reply="ok")
    c = make_customer(name="Ada Lovelace", email="ada.private@example.com", phone="+1 415 555 9999")
    client.post(
        "/api/activities",
        json={
            "title": "Call back on +44 20 7946 0123",
            "description": "Reach her at ada.personal@gmail.com, door code password: 4455",
            "customer_id": c["id"],
        },
        headers=admin_headers,
    )
    client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers)
    client.post(
        "/api/ai/follow-up-email",
        json={"customer_id": c["id"], "purpose": "Confirm meeting", "additional_context": "cc boss@acme.com, tel 0161 496 0000"},
        headers=rep_headers,
    )
    client.post(
        "/api/ai/assistant", json={"customer_id": c["id"], "question": "Is ada.private@example.com correct?"}, headers=rep_headers
    )
    assert len(stub.prompts) == 3
    joined = "\n".join(stub.prompts) + "\n".join(str(c.get("system")) for c in stub.calls)
    forbidden = [
        "ada.private@example.com", "555 9999", "7946 0123", "ada.personal@gmail.com", "4455",
        "boss@acme.com", "496 0000", admin_user.email, "Secret123!", "hashed_password",
    ]
    for value in forbidden:
        assert value not in joined, f"PII leaked to LLM: {value}"
    assert "Ada Lovelace" in joined  # name is intentionally kept to address the customer


# ---------------------------------------------------------------- connectivity verification endpoint


def test_verify_endpoint_reports_connectivity(client, admin_headers, rep_headers, monkeypatch):
    llm = _live_client(ai_model="claude-opus-5-5")
    llm._client.beta.messages = StubMessages(reply="OK")
    monkeypatch.setattr(llm._client.models, "retrieve", lambda model: SimpleNamespace(id=model, display_name="Claude Opus 5.5"))
    monkeypatch.setattr(ai_service, "get_llm", lambda: llm)

    assert client.post("/api/ai/verify", headers=rep_headers).status_code == 403  # managers/admins only
    body = client.post("/api/ai/verify", headers=admin_headers).json()
    assert body["connected"] is True and body["model_available"] is True
    assert body["model_display_name"] == "Claude Opus 5.5"
    assert body["error"] is None


def test_verify_endpoint_reports_unknown_model(client, admin_headers, monkeypatch):
    llm = _live_client(ai_model="claude-does-not-exist")

    def missing(model):
        raise anthropic.NotFoundError("not found", response=_resp(404), body=None)

    monkeypatch.setattr(llm._client.models, "retrieve", missing)
    monkeypatch.setattr(ai_service, "get_llm", lambda: llm)
    body = client.post("/api/ai/verify", headers=admin_headers).json()
    assert body["model_available"] is False
    assert "not available" in body["error"]


def test_verify_endpoint_without_key(client, admin_headers):
    body = client.post("/api/ai/verify", headers=admin_headers).json()
    assert body["connected"] is False
    assert "not configured" in body["error"]


# ---------------------------------------------------------------- regression: Anthropic 400 bodies


def _bad_request(err_type: str, message: str) -> anthropic.BadRequestError:
    body = {"type": "error", "error": {"type": err_type, "message": message}}
    return anthropic.BadRequestError(message, response=_resp(400), body=body)


_LOW_CREDIT = _bad_request(
    "invalid_request_error",
    "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.",
)


def test_low_credit_400_is_reported_as_billing_problem(caplog):
    """Regression: a billing 400 used to surface only as 'The AI provider rejected the request.'"""
    llm = _live_client()
    llm._client.beta.messages = StubMessages(error=_LOW_CREDIT)
    with caplog.at_level("ERROR", logger="app.services.ai_client"), pytest.raises(AIServiceError) as info:
        llm.complete("s", "p")
    assert info.value.status_code == 503
    assert "insufficient credit" in str(info.value)
    assert "Plans & Billing" in str(info.value)
    # Safe diagnostics are logged: status, error type and provider message, never the key.
    assert "status=400" in caplog.text and "type=invalid_request_error" in caplog.text
    assert "credit balance is too low" in caplog.text
    assert "sk-ant-test-key" not in caplog.text


def test_billing_error_type_is_reported_as_billing_problem():
    llm = _live_client()
    llm._client.beta.messages = StubMessages(error=_bad_request("billing_error", "Billing issue."))
    with pytest.raises(AIServiceError, match="insufficient credit"):
        llm.complete("s", "p")


def test_other_400_includes_sanitized_provider_message(caplog):
    llm = _live_client()
    leaky = _bad_request(
        "invalid_request_error",
        "max_tokens: must be >= 1. Context: ada@example.com sk-ant-api03-LEAKEDKEY123456 " + "x" * 500,
    )
    llm._client.beta.messages = StubMessages(error=leaky)
    with caplog.at_level("ERROR", logger="app.services.ai_client"), pytest.raises(AIServiceError) as info:
        llm.complete("s", "p")
    msg = str(info.value)
    assert info.value.status_code == 502
    assert msg.startswith("The AI provider rejected the request: max_tokens: must be >= 1.")
    for text in (msg, caplog.text):
        assert "ada@example.com" not in text and "LEAKEDKEY" not in text
    assert len(msg) < 400  # truncated


def test_verify_endpoint_surfaces_low_credit(client, admin_headers, monkeypatch):
    llm = _live_client(ai_model="claude-opus-5-5")
    llm._client.beta.messages = StubMessages(error=_LOW_CREDIT)
    monkeypatch.setattr(llm._client.models, "retrieve", lambda model: SimpleNamespace(id=model, display_name="Claude Opus 5.5"))
    monkeypatch.setattr(ai_service, "get_llm", lambda: llm)
    body = client.post("/api/ai/verify", headers=admin_headers).json()
    assert body["connected"] is False
    assert body["model_available"] is True  # the model exists; the account cannot be billed
    assert "insufficient credit" in body["error"]

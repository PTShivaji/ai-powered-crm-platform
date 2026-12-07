import pytest

from app.services import ai_service
from app.services.ai_client import AIServiceError

FAQ_TEXT = """What are your support hours?
Support is available Monday to Friday, 9am to 5pm.

How do I reset my password?
Use the Forgot password link on the sign-in page.
"""


class FakeLiveLLM:
    """Stands in for a configured LLM client; records prompts."""

    live = True
    model = "fake-model"

    def __init__(self, reply: str = "Live answer [1]", error: AIServiceError | None = None):
        self.reply = reply
        self.error = error
        self.prompts: list[str] = []

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str:
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return self.reply


@pytest.fixture
def fake_llm(monkeypatch):
    def _install(**kwargs) -> FakeLiveLLM:
        fake = FakeLiveLLM(**kwargs)
        monkeypatch.setattr(ai_service, "get_llm", lambda: fake)
        return fake

    return _install


def test_ai_status_demo(client, rep_headers):
    r = client.get("/api/ai/status", headers=rep_headers)
    assert r.json()["mode"] == "demo"


def test_customer_summary_demo_mode(client, rep_headers, make_customer):
    c = make_customer(name="Ada Lovelace", company="Analytical Engines")
    r = client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "demo"
    assert "Demo mode" in body["summary"]
    assert "Ada Lovelace" in body["summary"]


def test_follow_up_email_demo_mode(client, rep_headers, make_customer):
    c = make_customer(name="Ada Lovelace")
    r = client.post(
        "/api/ai/follow-up-email", json={"customer_id": c["id"], "purpose": "Renewal", "tone": "friendly"}, headers=rep_headers
    )
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "demo"
    assert body["subject"]
    assert body["body"].startswith("Hi Ada,")


def test_assistant_demo_tasks(client, rep_headers, make_customer):
    c = make_customer()
    for task in ("next_actions", "interaction_summary"):
        r = client.post("/api/ai/assistant", json={"customer_id": c["id"], "task": task}, headers=rep_headers)
        assert r.status_code == 200
        assert r.json()["mode"] == "demo"
    r = client.post("/api/ai/assistant", json={"question": "How is the pipeline?"}, headers=rep_headers)
    assert r.status_code == 200
    assert "CRM overview" in r.json()["answer"]


def test_ai_input_validation(client, rep_headers):
    assert client.post("/api/ai/customer-summary", json={"customer_id": 999}, headers=rep_headers).status_code == 404
    assert client.post("/api/ai/assistant", json={"question": "  "}, headers=rep_headers).status_code == 422
    assert client.post("/api/ai/assistant", json={"task": "next_actions"}, headers=rep_headers).status_code == 422
    assert client.post("/api/ai/faq-query", json={"question": ""}, headers=rep_headers).status_code == 422


def test_live_mode_excludes_contact_details_from_prompt(client, rep_headers, make_customer, fake_llm):
    fake = fake_llm(reply="A concise live summary.")
    c = make_customer(name="Ada Lovelace", email="ada.secret@example.com", phone="+1 555 9999")
    r = client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers)
    assert r.status_code == 200
    assert r.json() == {"customer_id": c["id"], "summary": "A concise live summary.", "mode": "live", "fallback_reason": None}
    prompt = fake.prompts[0]
    assert "Ada Lovelace" in prompt
    assert "ada.secret@example.com" not in prompt
    assert "555 9999" not in prompt


def test_live_follow_up_email_parses_subject(client, rep_headers, make_customer, fake_llm):
    fake_llm(reply="Subject: Next steps on your rollout\n\nDear Ada,\n\nThanks!\n\nBest,\nRep")
    c = make_customer()
    r = client.post("/api/ai/follow-up-email", json={"customer_id": c["id"]}, headers=rep_headers)
    assert r.status_code == 200
    assert r.json()["subject"] == "Next steps on your rollout"
    assert r.json()["body"].startswith("Dear Ada,")
    assert r.json()["mode"] == "live"


def test_live_provider_failure_serves_labeled_demo_fallback(client, rep_headers, make_customer, fake_llm):
    fake_llm(error=AIServiceError("The AI provider is temporarily unavailable.", 503))
    c = make_customer()
    r = client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "demo"  # never presented as a live answer
    assert body["fallback_reason"] == "Live AI unavailable: The AI provider is temporarily unavailable."
    assert "Demo mode" in body["summary"]


def test_live_provider_failure_returns_error_when_fallback_disabled(client, rep_headers, make_customer, fake_llm, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "ai_fallback_to_demo", False)
    fake_llm(error=AIServiceError("The AI provider is temporarily unavailable.", 503))
    c = make_customer()
    r = client.post("/api/ai/customer-summary", json={"customer_id": c["id"]}, headers=rep_headers)
    assert r.status_code == 503
    assert r.json()["detail"] == "The AI provider is temporarily unavailable."


def test_faq_upload_and_query_demo(client, admin_headers, rep_headers):
    r = client.post(
        "/api/faq/documents",
        files={"file": ("support.md", FAQ_TEXT.encode(), "text/markdown")},
        data={"title": "Support FAQ"},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    assert r.json()["chunk_count"] == 2

    r = client.post("/api/ai/faq-query", json={"question": "When is support available?"}, headers=rep_headers)
    body = r.json()
    assert body["found"] is True
    assert body["mode"] == "demo"
    assert body["sources"][0]["document_title"] == "Support FAQ"
    assert "Monday to Friday" in body["answer"]

    r = client.post("/api/ai/faq-query", json={"question": "Do you offer pizza delivery?"}, headers=rep_headers)
    assert r.json()["found"] is False
    assert r.json()["sources"] == []


def test_faq_live_not_found_maps_to_fallback(client, admin_headers, rep_headers, fake_llm):
    client.post("/api/faq/documents/text", json={"title": "FAQ", "content": FAQ_TEXT}, headers=admin_headers)
    fake_llm(reply="NOT_FOUND")
    r = client.post("/api/ai/faq-query", json={"question": "support hours on holidays?"}, headers=rep_headers)
    assert r.json()["found"] is False
    assert "couldn't find" in r.json()["answer"]


def test_faq_upload_rules(client, admin_headers, rep_headers):
    files = {"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")}
    assert client.post("/api/faq/documents", files=files, headers=admin_headers).status_code == 415
    files = {"file": ("doc.txt", FAQ_TEXT.encode(), "text/plain")}
    assert client.post("/api/faq/documents", files=files, headers=rep_headers).status_code == 403
    big = {"file": ("big.txt", b"a" * 1_000_001, "text/plain")}
    assert client.post("/api/faq/documents", files=big, headers=admin_headers).status_code == 413


def test_faq_delete(client, admin_headers):
    doc = client.post("/api/faq/documents/text", json={"title": "FAQ", "content": FAQ_TEXT}, headers=admin_headers).json()
    assert client.delete(f"/api/faq/documents/{doc['id']}", headers=admin_headers).status_code == 204
    assert client.get("/api/faq/documents", headers=admin_headers).json() == []

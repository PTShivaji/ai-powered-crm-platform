"""AI use-cases for the CRM. Chooses live LLM calls or labeled demo responses."""

import re
from functools import lru_cache

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Customer, User
from app.schemas.ai import (
    AssistantRequest,
    AssistantResponse,
    CustomerSummaryResponse,
    FaqQueryResponse,
    FaqSource,
    FollowUpEmailRequest,
    FollowUpEmailResponse,
)
from app.services import dashboard_service, demo_ai, faq_service
from app.services.ai_client import LLMClient
from app.services.customer_context import CustomerContext, build_customer_context

SYSTEM_PROMPT = (
    "You are an assistant embedded in a B2B CRM used by sales representatives. "
    "Use only the CRM data provided in the request; if the data does not contain the answer, say so plainly "
    "instead of guessing. Be concise, factual and professional. Use plain text with short paragraphs or "
    "simple numbered lists; do not use markdown headings or tables."
)

FAQ_NOT_FOUND = (
    "I couldn't find an answer to that in the FAQ knowledge base. "
    "Please contact the support team or upload a document that covers this topic."
)


@lru_cache
def get_llm() -> LLMClient:
    return LLMClient(get_settings())


def _mode(llm: LLMClient) -> str:
    return "live" if llm.live else "demo"


def crm_overview(db: Session) -> str:
    s = dashboard_service.get_summary(db)
    return (
        f"- Customers: {s.total_customers} ({s.active_customers} active)\n"
        f"- Leads: {s.total_leads} ({s.open_leads} open), lead conversion rate {s.conversion_rate}%\n"
        f"- Active opportunities: {s.active_opportunities}, pipeline value ${s.pipeline_value:,.0f}\n"
        f"- Won deals: {s.won_deals} (${s.won_value:,.0f}), lost deals: {s.lost_deals}, win rate {s.win_rate}%\n"
        f"- Overdue activities: {s.overdue_activities}"
    )


def customer_summary(db: Session, customer: Customer) -> CustomerSummaryResponse:
    llm = get_llm()
    ctx = build_customer_context(db, customer)
    if not llm.live:
        return CustomerSummaryResponse(customer_id=customer.id, summary=demo_ai.customer_summary(ctx), mode="demo")
    prompt = (
        f"<crm_data>\n{ctx.to_prompt_text()}\n</crm_data>\n\n"
        "Write a customer profile summary for a sales rep in 4-6 sentences: who the customer is, the state of the "
        "relationship, pipeline and won business, recent interactions, and any risks (such as overdue follow-ups)."
    )
    return CustomerSummaryResponse(customer_id=customer.id, summary=llm.complete(SYSTEM_PROMPT, prompt), mode="live")


_SUBJECT_RE = re.compile(r"^\s*subject\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)


def follow_up_email(db: Session, customer: Customer, req: FollowUpEmailRequest, sender: User) -> FollowUpEmailResponse:
    llm = get_llm()
    ctx = build_customer_context(db, customer)
    if not llm.live:
        subject, body = demo_ai.follow_up_email(ctx, req.purpose, req.tone, sender.full_name)
        return FollowUpEmailResponse(customer_id=customer.id, subject=subject, body=body, mode="demo")
    prompt = (
        f"<crm_data>\n{ctx.to_prompt_text()}\n</crm_data>\n\n"
        f"Write a {req.tone} follow-up email from {sender.full_name} to this customer.\n"
        f"Purpose of the email: {req.purpose}\n"
        + (f"Additional context from the sales rep: {req.additional_context}\n" if req.additional_context else "")
        + "Reference relevant open deals or recent interactions where helpful and propose a concrete next step. "
        "Do not invent facts, prices or dates that are not in the CRM data. Keep the body under 180 words.\n"
        "Format: the first line must be 'Subject: <subject line>', then a blank line, then the email body "
        "including greeting and sign-off."
    )
    text = llm.complete(SYSTEM_PROMPT, prompt)
    match = _SUBJECT_RE.search(text)
    if match:
        subject = match.group(1).strip()
        body = text[match.end():].strip()
    else:
        subject = f"Following up - {customer.company or customer.name}"
        body = text
    return FollowUpEmailResponse(customer_id=customer.id, subject=subject, body=body, mode="live")


_TASK_INSTRUCTIONS = {
    "next_actions": (
        "Suggest the 3-5 most valuable next actions the sales rep should take for this customer, as a numbered "
        "list. Each item should be one sentence, specific and grounded in the CRM data (deal stages, overdue or "
        "upcoming activities, account status)."
    ),
    "interaction_summary": (
        "Summarize this customer's interaction history: what has happened, what is pending or overdue, and the "
        "overall engagement trend. Keep it under 150 words."
    ),
}


def assistant(db: Session, req: AssistantRequest, customer: Customer | None) -> AssistantResponse:
    llm = get_llm()
    ctx: CustomerContext | None = build_customer_context(db, customer) if customer else None
    overview = crm_overview(db)

    if not llm.live:
        if req.task == "next_actions" and ctx:
            answer = demo_ai.next_actions(ctx)
        elif req.task == "interaction_summary" and ctx:
            answer = demo_ai.interaction_summary(ctx)
        else:
            answer = demo_ai.answer_question(ctx, req.question, overview)
        return AssistantResponse(answer=answer, task=req.task, customer_id=req.customer_id, mode="demo")

    data = f"<crm_overview>\n{overview}\n</crm_overview>\n"
    if ctx:
        data += f"\n<crm_data>\n{ctx.to_prompt_text()}\n</crm_data>\n"
    if req.task in _TASK_INSTRUCTIONS:
        instruction = _TASK_INSTRUCTIONS[req.task]
        if req.question.strip():
            instruction += f"\nThe rep also asked: {req.question.strip()}"
    else:
        instruction = f"Answer the sales rep's question using the CRM data above.\nQuestion: {req.question.strip()}"
    answer = llm.complete(SYSTEM_PROMPT, f"{data}\n{instruction}")
    return AssistantResponse(answer=answer, task=req.task, customer_id=req.customer_id, mode="live")


def faq_query(db: Session, question: str) -> FaqQueryResponse:
    llm = get_llm()
    mode = _mode(llm)
    chunks = faq_service.search(db, question)
    sources = [
        FaqSource(
            document_id=c.document_id,
            document_title=c.document_title,
            chunk_index=c.chunk_index,
            excerpt=c.content[:400],
            score=c.score,
        )
        for c in chunks
    ]
    if not chunks:
        return FaqQueryResponse(answer=FAQ_NOT_FOUND, found=False, sources=[], mode=mode)
    if not llm.live:
        return FaqQueryResponse(answer=demo_ai.faq_answer(chunks), found=True, sources=sources, mode="demo")

    passages = "\n\n".join(
        f'<source id="{i}" title="{c.document_title}">\n{c.content}\n</source>' for i, c in enumerate(chunks, 1)
    )
    prompt = (
        f"<faq_sources>\n{passages}\n</faq_sources>\n\n"
        f"Question: {question}\n\n"
        "Answer the question using only the FAQ sources above, citing them inline like [1] or [2]. "
        "If the sources do not contain the answer, reply with exactly NOT_FOUND and nothing else."
    )
    answer = llm.complete(
        "You answer customer FAQ questions strictly from the provided company documents. Never use outside knowledge.",
        prompt,
        max_tokens=2000,
    )
    if answer.strip() == "NOT_FOUND":
        return FaqQueryResponse(answer=FAQ_NOT_FOUND, found=False, sources=[], mode="live")
    return FaqQueryResponse(answer=answer, found=True, sources=sources, mode="live")

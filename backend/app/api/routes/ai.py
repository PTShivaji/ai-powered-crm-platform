from dataclasses import asdict

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession, ManagerOrAdmin
from app.core.config import get_settings
from app.models import Customer, FaqDocument
from app.schemas.ai import (
    AIStatus,
    AIVerifyResponse,
    AssistantRequest,
    AssistantResponse,
    CustomerSummaryRequest,
    CustomerSummaryResponse,
    FaqDocumentCreate,
    FaqDocumentOut,
    FaqQueryRequest,
    FaqQueryResponse,
    FollowUpEmailRequest,
    FollowUpEmailResponse,
)
from app.services import ai_service, faq_service
from app.services.common import get_or_404

router = APIRouter(prefix="/ai", tags=["ai"])
faq_router = APIRouter(prefix="/faq", tags=["faq"])

MAX_UPLOAD_BYTES = 1_000_000
ALLOWED_EXTENSIONS = (".txt", ".md", ".markdown")


@router.get("/status", response_model=AIStatus)
def ai_status(_: CurrentUser) -> AIStatus:
    llm = ai_service.get_llm()
    return AIStatus(
        mode="live" if llm.live else "demo",
        model=llm.model,
        retrieval="bm25-keyword",
        fallback_to_demo=get_settings().ai_fallback_to_demo,
    )


@router.post("/verify", response_model=AIVerifyResponse)
def ai_verify(_: ManagerOrAdmin) -> AIVerifyResponse:
    """Live connectivity check: confirms the configured model exists for this key and a real request succeeds."""
    result = ai_service.get_llm().verify()
    return AIVerifyResponse(**asdict(result))


@router.post("/customer-summary", response_model=CustomerSummaryResponse)
def customer_summary(body: CustomerSummaryRequest, db: DbSession, _: CurrentUser) -> CustomerSummaryResponse:
    customer = get_or_404(db, Customer, body.customer_id, "Customer")
    return ai_service.customer_summary(db, customer)


@router.post("/follow-up-email", response_model=FollowUpEmailResponse)
def follow_up_email(body: FollowUpEmailRequest, db: DbSession, user: CurrentUser) -> FollowUpEmailResponse:
    customer = get_or_404(db, Customer, body.customer_id, "Customer")
    return ai_service.follow_up_email(db, customer, body, user)


@router.post("/assistant", response_model=AssistantResponse)
def assistant(body: AssistantRequest, db: DbSession, _: CurrentUser) -> AssistantResponse:
    customer = get_or_404(db, Customer, body.customer_id, "Customer") if body.customer_id is not None else None
    if body.task == "question" and not body.question.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="question is required")
    if body.task != "question" and customer is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"customer_id is required for task '{body.task}'"
        )
    return ai_service.assistant(db, body, customer)


@router.post("/faq-query", response_model=FaqQueryResponse)
def faq_query(body: FaqQueryRequest, db: DbSession, _: CurrentUser) -> FaqQueryResponse:
    return ai_service.faq_query(db, body.question)


def _doc_out(doc: FaqDocument) -> FaqDocumentOut:
    return FaqDocumentOut(
        id=doc.id,
        title=doc.title,
        filename=doc.filename,
        chunk_count=len(doc.chunks),
        char_count=len(doc.content),
        created_at=doc.created_at,
    )


@faq_router.get("/documents", response_model=list[FaqDocumentOut])
def list_documents(db: DbSession, _: CurrentUser) -> list[FaqDocumentOut]:
    docs = db.scalars(select(FaqDocument).options(selectinload(FaqDocument.chunks)).order_by(FaqDocument.created_at.desc()))
    return [_doc_out(d) for d in docs]


@faq_router.post("/documents", response_model=FaqDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    db: DbSession,
    user: ManagerOrAdmin,
    file: UploadFile = File(...),
    title: str | None = Form(default=None, max_length=200),
) -> FaqDocumentOut:
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="File exceeds the 1 MB limit")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="File must be UTF-8 text") from None
    if len(text.strip()) < 10:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Document is empty or too short")
    doc_title = (title or "").strip() or filename.rsplit(".", 1)[0]
    doc = faq_service.create_document(db, doc_title, text, filename, user.id)
    return _doc_out(doc)


@faq_router.post("/documents/text", response_model=FaqDocumentOut, status_code=status.HTTP_201_CREATED)
def create_text_document(body: FaqDocumentCreate, db: DbSession, user: ManagerOrAdmin) -> FaqDocumentOut:
    doc = faq_service.create_document(db, body.title, body.content, None, user.id)
    return _doc_out(doc)


@faq_router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int, db: DbSession, _: ManagerOrAdmin) -> Response:
    doc = get_or_404(db, FaqDocument, doc_id, "FAQ document")
    db.delete(doc)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

"""Lead conversion: a lead becomes a customer record (and optionally an opportunity)."""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Customer, Lead, Opportunity
from app.schemas.lead import LeadConvertRequest
from app.services.common import utcnow


def convert_lead(db: Session, lead: Lead, req: LeadConvertRequest) -> tuple[Customer, Opportunity | None, bool]:
    if lead.status == "converted":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lead has already been converted")
    if lead.status == "unqualified":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unqualified leads cannot be converted. Update the lead status first.",
        )

    # Re-use an existing customer with the same email rather than creating a duplicate.
    customer = db.scalar(select(Customer).where(func.lower(Customer.email) == lead.email.lower()))
    created = customer is None
    if customer is None:
        customer = Customer(
            name=lead.name,
            email=lead.email,
            phone=lead.phone,
            company=lead.company,
            industry=req.industry,
            location=req.location,
            status="active",
            owner_id=lead.assigned_to_id,
        )
        db.add(customer)
        db.flush()

    opportunity = None
    if req.create_opportunity:
        opportunity = Opportunity(
            title=req.opportunity_title or f"{lead.company or lead.name} - New deal",
            customer_id=customer.id,
            owner_id=lead.assigned_to_id,
            stage="qualified",
            value=req.opportunity_value if req.opportunity_value is not None else lead.estimated_value,
        )
        db.add(opportunity)

    lead.status = "converted"
    lead.converted_customer_id = customer.id
    lead.converted_at = utcnow()
    db.commit()
    db.refresh(lead)
    db.refresh(customer)
    if opportunity is not None:
        db.refresh(opportunity)
    return customer, opportunity, created

"""Idempotent demo data seeding (runs only when the users table is empty)."""

import logging
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Activity, Customer, Lead, Opportunity, User
from app.services import faq_service
from app.services.common import utcnow

logger = logging.getLogger(__name__)

DEMO_PASSWORD = "Password123!"

USERS = [
    ("admin@nimbuscrm.dev", "Alex Morgan", "admin"),
    ("manager@nimbuscrm.dev", "Priya Desai", "manager"),
    ("rep@nimbuscrm.dev", "Jordan Lee", "sales_rep"),
    ("sam@nimbuscrm.dev", "Sam Carter", "sales_rep"),
]

CUSTOMERS = [
    ("Olivia Bennett", "olivia.bennett@northwind.example", "+1 415 555 0101", "Northwind Traders", "Retail", "San Francisco, CA", "active"),
    ("Marcus Chen", "marcus.chen@contoso.example", "+1 206 555 0144", "Contoso Ltd", "Technology", "Seattle, WA", "active"),
    ("Sofia Alvarez", "sofia@fabrikam.example", "+1 512 555 0190", "Fabrikam Inc", "Manufacturing", "Austin, TX", "active"),
    ("Daniel Okafor", "d.okafor@adatum.example", "+44 20 7946 0011", "Adatum Corp", "Financial Services", "London, UK", "active"),
    ("Emma Schmidt", "emma.schmidt@litware.example", "+49 30 5550 1234", "Litware GmbH", "Technology", "Berlin, DE", "active"),
    ("Rahul Mehta", "rahul.mehta@tailspin.example", "+91 22 5550 7788", "Tailspin Toys", "Retail", "Mumbai, IN", "prospect"),
    ("Grace Kim", "grace.kim@woodgrove.example", "+1 212 555 0167", "Woodgrove Bank", "Financial Services", "New York, NY", "active"),
    ("Liam O'Connor", "liam@proseware.example", "+353 1 555 0199", "Proseware", "Healthcare", "Dublin, IE", "inactive"),
    ("Chloe Martin", "chloe.martin@wingtip.example", "+33 1 5550 4321", "Wingtip Solutions", "Consulting", "Paris, FR", "active"),
    ("Noah Williams", "noah.w@lucerne.example", "+1 617 555 0133", "Lucerne Publishing", "Media", "Boston, MA", "churned"),
    ("Aisha Rahman", "aisha.rahman@relecloud.example", "+971 4 555 0102", "Relecloud", "Technology", "Dubai, AE", "active"),
    ("Ben Foster", "ben.foster@alpineski.example", "+1 303 555 0175", "Alpine Ski House", "Hospitality", "Denver, CO", "prospect"),
]

LEADS = [
    ("Hannah Lewis", "Blue Yonder Airlines", "hannah.lewis@blueyonder.example", "website", "new", 18000),
    ("Victor Nguyen", "Coho Winery", "victor@cohowinery.example", "referral", "contacted", 9500),
    ("Isabella Rossi", "Fourth Coffee", "isabella@fourthcoffee.example", "event", "qualified", 32000),
    ("Ethan Brooks", "Graphic Design Institute", "ethan.brooks@gdi.example", "cold_call", "unqualified", 4000),
    ("Mia Johnson", "Humongous Insurance", "mia.johnson@humongous.example", "email_campaign", "qualified", 56000),
    ("Lucas Silva", "Margie's Travel", "lucas@margiestravel.example", "social_media", "new", 7200),
    ("Zara Ahmed", "Southridge Video", "zara.ahmed@southridge.example", "website", "contacted", 14500),
    ("Oscar Petrov", "Trey Research", "oscar.petrov@treyresearch.example", "referral", "qualified", 41000),
    ("Amelia Clarke", "VanArsdel Ltd", "amelia.clarke@vanarsdel.example", "event", "new", 22000),
    ("Kenji Tanaka", "Wide World Importers", "kenji@wideworld.example", "website", "contacted", 12800),
    ("Fatima Zahra", "World Wide Importers", "fatima@wwi.example", "email_campaign", "unqualified", 3000),
    ("Ryan Murphy", "School of Fine Art", "ryan.murphy@sofa.example", "other", "new", 6500),
]

# (customer index, title, stage, value, days until expected close, days since closed or None)
OPPORTUNITIES = [
    (0, "POS system rollout", "negotiation", 48000, 14, None),
    (0, "Loyalty analytics add-on", "won", 12500, None, 160),
    (1, "Cloud migration phase 2", "proposal", 86000, 30, None),
    (1, "Security audit", "won", 24000, None, 128),
    (2, "Factory IoT pilot", "qualified", 35000, 45, None),
    (2, "ERP integration", "won", 61000, None, 95),
    (3, "Risk dashboard", "won", 39000, None, 70),
    (3, "Compliance reporting", "lost", 27000, None, 64),
    (4, "Data platform license", "negotiation", 72000, 10, None),
    (4, "Developer training", "won", 8800, None, 40),
    (5, "Holiday campaign CRM", "new", 15000, 60, None),
    (6, "Wealth portal redesign", "proposal", 94000, 25, None),
    (6, "Branch analytics", "won", 52000, None, 20),
    (7, "Patient engagement suite", "lost", 33000, None, 110),
    (8, "Consulting partnership", "won", 18500, None, 8),
    (9, "Subscription renewal", "lost", 21000, None, 35),
    (10, "AI support assistant", "qualified", 46000, 35, None),
    (10, "Annual support contract", "won", 29000, None, 3),
    (11, "Booking platform", "new", 19000, 75, None),
]

# (customer index or None, title, type, priority, status, due offset days, description)
ACTIVITIES = [
    (0, "Negotiation call with procurement", "call", "high", "pending", 2, "Discuss volume discount and payment terms."),
    (0, "Send revised POS proposal", "email", "high", "completed", -6, "Updated pricing sent after legal review."),
    (1, "Cloud migration workshop", "meeting", "medium", "pending", 5, "Architecture deep-dive with their platform team."),
    (1, "Follow up on proposal questions", "task", "high", "pending", -2, "Customer asked about data residency."),
    (2, "IoT pilot kickoff prep", "task", "medium", "in_progress", 3, "Prepare success criteria document."),
    (3, "Quarterly business review", "meeting", "medium", "completed", -12, "Reviewed risk dashboard adoption."),
    (4, "Contract redlines review", "task", "high", "pending", 1, "Legal has 3 open comments."),
    (4, "Intro call with new CTO", "call", "medium", "completed", -20, "Positive reception, wants roadmap."),
    (5, "Discovery call", "call", "medium", "pending", -4, "Understand campaign requirements."),
    (6, "Portal redesign demo", "meeting", "high", "pending", 7, "Demo new UX prototypes to stakeholders."),
    (6, "Send case studies", "email", "low", "completed", -9, "Shared two banking case studies."),
    (7, "Win-back check-in", "reminder", "low", "pending", 14, "Reconnect after lost deal."),
    (8, "Partnership agreement signature", "task", "medium", "completed", -8, None),
    (10, "AI assistant scoping session", "meeting", "high", "pending", 4, "Define intents and integration points."),
    (11, "Send booking platform brochure", "email", "low", "pending", 0, None),
    (None, "Update Q3 sales forecast", "task", "medium", "pending", 6, "Internal: refresh pipeline forecast."),
]

SAMPLE_FAQ = """# Nimbus CRM Customer FAQ

What are your support hours?
Our support team is available Monday to Friday, 8:00 AM to 8:00 PM Eastern Time. Premium plan customers have 24/7 phone support for critical (P1) issues.

How do I reset my password?
Click "Forgot password" on the sign-in page and enter your work email. A reset link valid for 30 minutes will be sent to you. Administrators can also trigger a reset from Settings > Users.

What payment methods do you accept?
We accept all major credit cards, ACH bank transfer and wire transfer. Annual plans can be paid by invoice with net-30 terms.

What is your refund policy?
Monthly plans can be cancelled at any time and are not refunded for the current month. Annual plans can be refunded on a pro-rated basis within the first 60 days.

How is my data protected?
All data is encrypted in transit with TLS 1.2+ and at rest with AES-256. We are SOC 2 Type II certified and perform annual third-party penetration tests.

Can I import data from another CRM?
Yes. You can import customers, leads and opportunities from CSV files, or use our migration service for Salesforce and HubSpot. Migration is free for annual plans.

What integrations are available?
Nimbus CRM integrates with Microsoft 365, Google Workspace, Slack, Microsoft Teams and Zapier. A REST API is available on all paid plans.

How many users are included in each plan?
The Starter plan includes up to 5 users, Professional up to 50 users, and Enterprise has unlimited users with volume pricing.
"""


def seed_demo_data(db: Session) -> bool:
    if (db.scalar(select(func.count(User.id))) or 0) > 0:
        return False

    now = utcnow()
    hashed = hash_password(DEMO_PASSWORD)
    users = [User(email=e, full_name=n, role=r, hashed_password=hashed) for e, n, r in USERS]
    db.add_all(users)
    db.flush()
    reps = [users[2], users[3], users[1]]

    customers = []
    for i, (name, email, phone, company, industry, location, status) in enumerate(CUSTOMERS):
        c = Customer(
            name=name, email=email, phone=phone, company=company, industry=industry, location=location,
            status=status, owner_id=reps[i % len(reps)].id, created_at=now - timedelta(days=200 - i * 12),
        )
        customers.append(c)
    db.add_all(customers)
    db.flush()

    for i, (name, company, email, source, status, value) in enumerate(LEADS):
        db.add(Lead(
            name=name, company=company, email=email, source=source, status=status,
            estimated_value=Decimal(value), assigned_to_id=reps[i % len(reps)].id,
            phone=f"+1 555 010 {1000 + i}", created_at=now - timedelta(days=60 - i * 4),
        ))
    # A couple of already-converted leads so the conversion rate is meaningful.
    for idx, ci in ((0, 8), (1, 10)):
        c = customers[ci]
        db.add(Lead(
            name=c.name, company=c.company, email=c.email, source="referral" if idx else "website",
            status="converted", estimated_value=Decimal(20000), assigned_to_id=c.owner_id,
            converted_customer_id=c.id, converted_at=now - timedelta(days=30), created_at=now - timedelta(days=90),
        ))

    for ci, title, stage, value, close_in, closed_ago in OPPORTUNITIES:
        c = customers[ci]
        db.add(Opportunity(
            title=title, customer_id=c.id, owner_id=c.owner_id, stage=stage, value=Decimal(value),
            expected_close_date=(now + timedelta(days=close_in)).date() if close_in is not None else None,
            closed_at=now - timedelta(days=closed_ago) if closed_ago is not None else None,
            created_at=now - timedelta(days=(closed_ago or 0) + 30),
        ))

    for ci, title, type_, priority, status, due_offset, desc in ACTIVITIES:
        c = customers[ci] if ci is not None else None
        db.add(Activity(
            title=title, description=desc, type=type_, priority=priority, status=status,
            customer_id=c.id if c else None, owner_id=c.owner_id if c else users[1].id,
            due_date=now + timedelta(days=due_offset),
            completed_at=now + timedelta(days=due_offset) if status == "completed" else None,
            updated_at=now + timedelta(days=min(due_offset, 0)),
        ))
    db.commit()

    faq_service.create_document(db, "Nimbus CRM Customer FAQ", SAMPLE_FAQ, "nimbus-faq.md", users[0].id)
    logger.info("Seeded demo data (%d customers, %d leads)", len(CUSTOMERS), len(LEADS) + 2)
    return True

"""Deterministic demo-mode responses, built from real CRM data with simple rules.

Used only when no LLM API key is configured. Every response is clearly labeled.
"""

from decimal import Decimal

from app.services.customer_context import CustomerContext
from app.services.faq_service import RetrievedChunk

DEMO_LABEL = "[Demo mode - deterministic response; configure ANTHROPIC_API_KEY for live AI]"


def _money(v: Decimal) -> str:
    return f"${v:,.0f}"


def customer_summary(ctx: CustomerContext) -> str:
    company = f" at {ctx.company}" if ctx.company else ""
    industry = f" in the {ctx.industry} industry" if ctx.industry else ""
    parts = [
        f"{ctx.name}{company} is {"an" if ctx.status[0] in "aeiou" else "a"} {ctx.status} customer{industry}"
        f"{f' based in {ctx.location}' if ctx.location else ''}, on record since {ctx.customer_since}.",
    ]
    open_opps = ctx.open_opportunities
    won = [o for o in ctx.opportunities if o["stage"] == "won"]
    if ctx.opportunities:
        parts.append(
            f"There are {len(ctx.opportunities)} opportunities on file: {len(open_opps)} open "
            f"({_money(ctx.open_value)} in pipeline) and {len(won)} won ({_money(ctx.won_value)})."
        )
        if open_opps:
            top = max(open_opps, key=lambda o: Decimal(o["value"]))
            parts.append(f"The largest open deal is \"{top['title']}\" at the {top['stage']} stage ({_money(Decimal(top['value']))}).")
    else:
        parts.append("No opportunities have been recorded yet.")
    parts.append(
        f"Interaction history: {len(ctx.completed_activities)} completed and {len(ctx.pending_activities)} open activities"
        + (f", including {len(ctx.overdue_activities)} overdue." if ctx.overdue_activities else ".")
    )
    return f"{DEMO_LABEL}\n\n" + " ".join(parts)


def next_actions(ctx: CustomerContext) -> str:
    actions: list[str] = []
    for a in ctx.overdue_activities[:2]:
        actions.append(f"Complete the overdue {a['type']} \"{a['title']}\" (due {a['due_date']}).")
    for o in ctx.open_opportunities:
        if o["stage"] == "negotiation":
            actions.append(f"Push \"{o['title']}\" to close: confirm final terms and decision makers.")
        elif o["stage"] == "proposal":
            actions.append(f"Follow up on the proposal for \"{o['title']}\" and address open questions.")
        elif o["stage"] in ("new", "qualified"):
            actions.append(f"Schedule a discovery/demo meeting to advance \"{o['title']}\".")
    if not ctx.open_opportunities and ctx.status == "active":
        actions.append("Explore upsell or expansion opportunities - no open deals are currently in the pipeline.")
    if not ctx.pending_activities:
        actions.append("Schedule a check-in call; there are no upcoming activities planned.")
    if ctx.status in ("inactive", "churned"):
        actions.append("Run a win-back conversation to understand why the account went quiet.")
    numbered = "\n".join(f"{i}. {a}" for i, a in enumerate(actions[:5], 1)) or "1. No actions suggested."
    return f"{DEMO_LABEL}\n\nSuggested next actions for {ctx.name}:\n{numbered}"


def interaction_summary(ctx: CustomerContext) -> str:
    if not ctx.activities:
        return f"{DEMO_LABEL}\n\nNo interactions have been recorded for {ctx.name} yet."
    lines = [f"- [{a['type']}] {a['title']} ({a['status']}{', due ' + a['due_date'] if a['due_date'] else ''})" for a in ctx.activities[:8]]
    return (
        f"{DEMO_LABEL}\n\n{ctx.name} has {len(ctx.activities)} recorded interactions "
        f"({len(ctx.completed_activities)} completed, {len(ctx.pending_activities)} open). Most recent:\n" + "\n".join(lines)
    )


def answer_question(ctx: CustomerContext | None, question: str, crm_overview: str) -> str:
    q = question.lower()
    if ctx is None:
        return f"{DEMO_LABEL}\n\nHere is the current CRM overview:\n{crm_overview}\n\nSelect a customer to ask customer-specific questions."
    if any(w in q for w in ("deal", "opportunit", "pipeline", "revenue", "value")):
        if not ctx.opportunities:
            return f"{DEMO_LABEL}\n\n{ctx.name} has no opportunities on record."
        lines = [f"- {o['title']}: {o['stage']}, {_money(Decimal(o['value']))}" for o in ctx.opportunities]
        return f"{DEMO_LABEL}\n\nOpportunities for {ctx.name}:\n" + "\n".join(lines)
    if any(w in q for w in ("activit", "meeting", "call", "email", "follow", "task", "interaction")):
        return interaction_summary(ctx)
    if any(w in q for w in ("next", "should", "recommend", "action")):
        return next_actions(ctx)
    return customer_summary(ctx)


def follow_up_email(ctx: CustomerContext, purpose: str, tone: str, sender: str) -> tuple[str, str]:
    first_name = ctx.name.split()[0]
    greeting = f"Dear {ctx.name}," if tone == "formal" else f"Hi {first_name},"
    deal = ctx.open_opportunities[0]["title"] if ctx.open_opportunities else None
    subject = f"Following up: {deal}" if deal else f"Following up from {ctx.company or 'our recent conversation'}"
    body_lines = [
        greeting,
        "",
        f"Thank you for your continued partnership{f' with {ctx.company}' if ctx.company else ''}. "
        f"I'm reaching out regarding: {purpose.strip().rstrip('.')}.",
    ]
    if deal:
        body_lines.append(f"I'd also like to align on next steps for {deal} and answer any open questions.")
    body_lines += [
        "",
        "Would you have 30 minutes later this week for a short call?",
        "",
        "Best regards," if tone != "friendly" else "Cheers,",
        sender,
        "",
        DEMO_LABEL,
    ]
    return subject, "\n".join(body_lines)


def faq_answer(chunks: list[RetrievedChunk]) -> str:
    top = chunks[0]
    return f"{DEMO_LABEL}\n\nAccording to \"{top.document_title}\":\n\n{top.content}"

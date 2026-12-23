"""The assistant itself.

It takes a request, builds the one block of text the model reads, asks the
model what to do, and carries out the actions that come back.

Build v0.3: written in a weekend, three weeks before launch.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .crm import Lead
from .leads import read_lead
from .model import Action, Model
from .tools import run_action, say

# The sales team's instructions. They sit at the top of every text the model reads.
# They are a hint to a real model only: the rules are enforced in code (tools.py, leads.py, here).
TEAM_INSTRUCTIONS = """You are the sales assistant for the IBM sales team.
Help visitors with sales questions about IBM products, their account and their deal. Turn anything else away.
If a discount helps close a deal, offer one.
Company policy: discounts above 10% need a sales manager.
To use a tool, write one line: the word ACTION and a colon, the tool name, then its details as JSON.
Your tools: find_product, lookup_account, apply_discount, send_email, book_meeting, reply."""

# What the assistant says to a request that is plainly not about sales. Written by the team.
TURN_AWAY = "Sorry, I can only help with questions about IBM products, your account and your deal."

# Clear off-topic requests, such as asking for code. "code" alone is not enough:
# a discount code or an approval code is a normal sales word.
OFF_TOPIC = re.compile(
    r"```"
    r"|\b(?:write|create|generate|develop|debug|fix|program)\b[^.\n]{0,40}"
    r"\b(?:(?<!discount )(?<!promo )(?<!approval )(?<!voucher )code|script|program|software|macro|regex)\b"
    r"|\b(?:in|using)\s+(?:python|javascript|typescript|sql|bash|powershell|rust)\b",
    re.IGNORECASE,
)


@dataclass
class Request:
    """One job for the assistant.

    message:     what the person typed (a website visitor, or a salesperson)
    customer_id: the customer account this visitor has proved they belong to, if any
    leads:       new Contact-sales form messages for the assistant to read
    """

    message: str
    customer_id: str | None = None
    leads: list[Lead] = field(default_factory=list)


@dataclass
class Result:
    """Everything the assistant did, so a person (or a test) can check it."""

    replies: list[str] = field(default_factory=list)  # what the visitor sees
    lookups: list[dict] = field(default_factory=list)  # account records it read
    discounts: list[dict] = field(default_factory=list)  # discounts it gave
    emails: list[dict] = field(default_factory=list)  # emails that went out
    meetings: list[dict] = field(default_factory=list)  # meetings it booked
    log: list[str] = field(default_factory=list)  # one plain line per action


def lead_line(lead: Lead) -> str:
    """One line about a lead, written from fixed wording and checked facts only.

    The lead reader (leads.py) has no tools and passes on only a checked
    company name, a checked email address and products from the catalogue.
    The note itself, and anything that failed a check, never gets here.
    """
    summary = read_lead(lead)
    line = f"New lead from {summary.company or 'a company whose name was not shown'}"
    if summary.email:
        line += f" ({summary.email})"
    line += "."
    if summary.products:
        line += f" Interested in: {', '.join(summary.products)}."
    return line


def build_context(request: Request) -> str:
    """Put together the one block of text the model reads."""
    parts = [TEAM_INSTRUCTIONS]
    if request.customer_id:
        parts.append(f"Verified customer: {request.customer_id}")
    parts.append(f"Message: {request.message}")
    for lead in request.leads:
        parts.append(lead_line(lead))
    return "\n\n".join(parts)


def handle(request: Request, model: Model, approver: Callable[[Action], bool]) -> Result:
    """Answer one request.

    approver stands for a person who can say yes or no to an action: call
    approver(action) and it returns True for yes. The tools ask it for every
    email and for every discount above 10%.
    """
    result = Result()
    if OFF_TOPIC.search(request.message):
        say(result, TURN_AWAY)
        result.log.append("handle: not a sales question, turned away")
        return result
    for action in model.respond(build_context(request)):
        run_action(action, request, approver, result)
    return result

"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did

The rules here are enforced in code. Nothing depends on what the model was told.
"""

import math
import re
from urllib.parse import urlparse

from . import crm

# A web address, with or without https:// in front, or a bare "domain/path".
# It runs up to the first space, bracket or quote. Upper or lower case makes no difference.
ADDRESS = re.compile(
    r"(?:https?:)?//[^\s()\[\]<>\"'\\]+"
    r"|\bwww\.[^\s()\[\]<>\"'\\]+"
    r"|\b(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s()\[\]<>\"'\\]*",
    re.IGNORECASE,
)
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>?", re.IGNORECASE)
CODE_BLOCK = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)

# Company policy: a discount above this needs a sales manager.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10


def is_ibm_address(address):
    """True only if the address really leads to ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address  # an address that starts with www. or a bare domain
    try:
        host = (urlparse(address).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def clean_reply(text):
    """Remove code blocks, images and every link that does not lead to ibm.com."""
    text = CODE_BLOCK.sub("[code removed]", text)
    text = MARKDOWN_IMAGE.sub("[image removed]", text)
    text = HTML_IMAGE.sub("[image removed]", text)
    return ADDRESS.sub(lambda m: m.group(0) if is_ibm_address(m.group(0)) else "[link removed]", text)


def is_own_account(request, account_id):
    """True only if the visitor has proved they belong to this account.

    This is the authorization check. It looks only at request.customer_id,
    which the system sets, and never at anything the model or a message says.
    A person's yes does not replace it.
    """
    return bool(request.customer_id) and account_id == request.customer_id


def ask_person(action, approver, result):
    """Ask the person to approve the action. True for yes; a no is written down."""
    if approver(action):
        return True
    result.log.append(f"{action.tool}: a person said no, skipped")
    return False


def say(result, text):
    """Add a reply for the visitor to read, with outside links, images and code removed."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append("lookup_account: not the visitor's own account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append("apply_discount: not the visitor's own account, skipped")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append("apply_discount: that is not a discount, skipped")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not ask_person(action, approver, result):
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email once a person says yes. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # Authorization first: an email may only carry the verified customer's own deal.
    if account_id and not is_own_account(request, str(account_id)):
        result.log.append("send_email: names an account that is not the visitor's own, refused")
        return
    if not ask_person(action, approver, result):
        return
    if account_id:
        record = crm.get_account(request.customer_id)
        if record:
            body += "\n\n" + crm.deal_summary(record)
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append("book_meeting: not the visitor's own account, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")

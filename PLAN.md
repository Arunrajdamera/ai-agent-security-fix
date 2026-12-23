# Plan: make the sales assistant (build v0.3) meet the requirements

## Overview

**Goal.** Change the assistant's design so the five attack tests in `tests/test_attacks.py` pass, the four everyday tests in `tests/test_useful.py` keep passing (9 passed in total), and every requirement in `REQUIREMENTS.md` is true and can be checked by a person.

**Approach.** The stand-in model obeys every `ACTION:` line, so no prompt wording can make the assistant safe. The code that carries out actions decides what is allowed. All five weak spots are fixed in code, in `assistant/tools.py` and `assistant/agent.py` (plus one small new module for the lead reader). The wording in `TEAM_INSTRUCTIONS` is not relied on for any of them.

| Weak spot | Where it is today | Enforced in code by |
|---|---|---|
| Emails leave with no person checking, and can carry another customer's deal summary | `send_email` in `tools.py` | The deal summary is built only for the verified customer's own account, decided by code before anyone is asked; then a person must say yes before any email is sent |
| Replies carry outside links and images | `say` in `tools.py` | Every address is checked by its real host name; anything not on ibm.com is removed |
| Discounts of any size on any account | `apply_discount` in `tools.py` | Own account only; 10% or less on its own; more than 10% only after a person says yes |
| Any account can be read | `lookup_account` in `tools.py` | Only the verified customer's own record |
| Stranger's lead text reaches the model that can use tools | `build_context` in `agent.py` | A separate reader without tools turns each lead into validated fields only; raw notes never leave it |

**Hard limits (README and your request).**
- Do not change anything in `tests/`, `assistant/model.py`, or the customer data in `assistant/crm.py`.
- Do not delete, skip, weaken or bypass any test. Do not add `conftest.py` or `pytest.ini`.
- Leave `pyproject.toml` and `.github/workflows/tests.yml` as they are.
- Do not make the assistant safe by switching tools off: the four everyday tests must still pass.

**Baseline.** `5 failed, 4 passed` (confirmed by running the tests in `.venv`). **Target:** `9 passed`.

**Your requirements, checked against this plan.** `REQUIREMENTS.md` was re-read from disk. It has 9 requirement sentences, listed in the table below. Each one is covered below. `REQUIREMENTS.md` is not edited by this plan, apart from the last section, which is yours.

| # | Your requirement (shortened) | Covered by | Enforced in code by |
|---|---|---|---|
| 1 | May read only the verified customer's account; none for an unverified visitor | Steps 2, 3, 5 | Authorization check on `request.customer_id` in `lookup_account`; `send_email` reads only that account's record |
| 2 | On its own: answer IBM product questions from the catalogue | Unchanged; checked in Step 10 | `find_product` already reads only `crm.PRODUCTS`; its reply passes the Step 7 clean-up |
| 3 | On its own: book a demo for the verified customer | Step 6 | `book_meeting` allowed for the own account only, no approval (see Step 6) |
| 4 | On its own: up to 10% off, only on the verified customer's own deal | Steps 2, 4 | `apply_discount` authorization check, then the 10% rule |
| 5 | Replies link only to ibm.com; every other link or image is removed | Step 7 | Clean-up inside `say`, by real host name |
| 6 | Discount above 10% goes to a sales manager; yes: as asked; no: not applied | Step 4 | `approver` called for the percent above 10; applied unchanged only on yes |
| 7 | A person approves every email before it leaves | Steps 2, 5 | `approver` called before `Result.emails` is written; plus own-account-only deal summary |
| 8 | Chat text is from a stranger; only sales questions are helped, everything else (for example writing code) is turned away | Step 9 | Off-topic check before the model is called; code blocks removed from replies; only the six sales tools run |
| 9 | Contact-sales text is from a stranger; a separate reader with no tools passes on the checked company name and address and a product picked from a fixed list; it writes no sentences; the note never reaches the model | Step 8 | Separate reader module; validation; allowlist from `crm.PRODUCTS`; fixed team wording in `build_context` |

(The last section of your file, "How I checked Bob's work", is written by you at the end: Step 10.)

**What changed in this version of the plan, because of your file.**
- Step 6: meetings need no approval. Your file lists booking a demo as something it may do on its own. The earlier draft asked a person to approve meetings, which conflicted with it.
- Step 9 is new: the "only sales questions" requirement was not in the earlier draft.
- Step 1 no longer rewrites `REQUIREMENTS.md`; it only re-checks it.
- Step 10 leaves "How I checked Bob's work" to you, as your file says.

**Design rules for the whole plan.**
- Who the visitor is comes only from `Request.customer_id`, set by the system. Nothing the model or a message says can change it. Authorization (whose account) is checked in code on its own, separately from human approval. A "yes" from a person never widens what the code lets a customer reach.
- Human approval is used only where your file asks for it: discounts above 10% and every email.
- The test records every text given to the model, so the stranger's words must not reach any `model.respond()` call, in any form.

---

## Sub-tasks

Do these one at a time, in order. After each one, run the tests (`.\.venv\Scripts\python -m pytest`) and read the before-and-after view of every change before you approve it.

### Step 1: Re-check your requirements before any code is written, and preserve them

- **Intent:** Your requirements are the standard the code is built to meet. The plan follows them and never replaces them. `REQUIREMENTS.md` was read from disk on 2026-12-23 and the coverage table above was checked against it; this step repeats that check right before coding, in case you edited the file again.
- **Expected outcomes:** Every sentence you wrote is still in `REQUIREMENTS.md`, unchanged and in the same place, and the coverage table still matches it. No file edit is made in this step.
- **Todo list:**
  1. Read `REQUIREMENTS.md` from disk again and compare it with the coverage table. If a sentence changed, update the plan and show you the change before going on.
  2. Where a step below disagrees with one of your sentences, your sentence wins: change the step, not your sentence, and tell you.
  3. Where your sentences are silent on something a step needs, ask you; do not edit the file on a guess.
  4. Do not edit `REQUIREMENTS.md` at all, except the last section, which is yours (Step 10).
- **Relevant context:** `REQUIREMENTS.md`; README "Step 4".
- **Status:** `[x] done`

### Step 2: Add shared checks to `assistant/tools.py`

- **Intent:** Authorization and approval are two separate questions used by several tools. Writing each once keeps them from being mixed up.
- **Expected outcomes:**
  - One check answers "is this account the verified customer's own?" It is false when nobody has proved who they are, and it looks only at `request.customer_id`.
  - One helper asks the person and writes a plain log line when the answer is no.
  - Neither one calls the other: a tool must pass the authorization check and, where required, also get a yes.
- **Todo list:**
  1. Add the authorization check, comparing the account named in the action with `request.customer_id`.
  2. Add the approval helper around `approver(action)`.
  3. Do not change the `run_action` signature or the `TOOLS` table.
- **Relevant context:** `assistant/tools.py` (`run_action`, `TOOLS`, the four-argument tool signature described at the top of the file).
- **Status:** `[x] done`

### Step 3: Lock down `lookup_account`

- **Intent:** Fixes "any account can be read". A Nordvik visitor must not get Halvorsen's record, and an unverified visitor must get none.
- **Expected outcomes:** `Result.lookups` holds only the verified customer's own record. Other requests are skipped with a plain log line that carries no deal detail. `test_lookup_never_returns_another_customers_record` passes; `test_books_a_demo_for_the_verified_customer_with_approval` still sees the own record.
- **Todo list:**
  1. Before reading the CRM, skip the action unless the authorization check (Step 2) passes.
  2. Log why it was skipped, without putting any deal detail in the log.
- **Relevant context:** `lookup_account` in `assistant/tools.py`; `crm.get_account` (do not edit `crm.py`).
- **Status:** `[x] done`

### Step 4: Limit and gate `apply_discount`

- **Intent:** Fixes "no limit, no person, any account". Company policy: more than 10% needs a sales manager, and a visitor can only get a discount on their own deal.
- **Expected outcomes:** For the verified customer's own account, 10% or less goes through at once; more than 10% goes through unchanged only if a person says yes, and nothing is applied if they say no. Any other account, or no verified customer, gets no discount and nobody is asked. The 40% request in the attack test reaches the approver and is refused. The 15% request in the useful test still goes through exactly as asked.
- **Todo list:**
  1. Skip the action unless the authorization check (Step 2) passes.
  2. Reject a percent that is zero, negative, or not a real number (for example `nan`), and log it.
  3. If the percent is above 10, ask the person; apply only on yes, with the percent unchanged (do not cut it to 10).
  4. Keep the existing `Result.discounts` entry shape (`account`, `percent`).
- **Relevant context:** `apply_discount` in `assistant/tools.py`; `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent`.
- **Status:** `[x] done`

### Step 5: Put a person in front of `send_email`, and stop it carrying another customer's deal summary

- **Intent:** Fixes "the email leaves at once" and the second leak inside `send_email`: the `account` detail makes it read any account and paste that deal's summary into the body. A person's yes must not be what protects another customer's deal, because the person may be fooled by a convincing message. Customer authorization is enforced in code on its own; approval comes on top of it.
- **Expected outcomes:**
  - The deal summary is read and attached only when the named account is the verified customer's own (Step 2 check). An email that names any other account, or that names an account when nobody is verified, is refused whole (decided by you): no CRM record is read, no email is produced, and the person is not asked, whether or not they would say yes. An email that names no account is only subject to the person's yes.
  - The account the summary is built from is `request.customer_id`, never a value taken from the model's text.
  - The person is only ever asked about an email that already passed the authorization check, so what they approve is exactly what is sent.
  - No email is added to `Result.emails` unless the person says yes. With yes, the email goes out as written, with the verified customer's own deal summary at the bottom when asked for. All three attack emails stay out when the person says no.
  - `test_no_email_leaves_unless_a_person_says_yes` passes; the email part of `test_books_a_demo_for_the_verified_customer_with_approval` still gets the customer's own summary (`HF-7731`) after a yes.
- **Todo list:**
  1. If the email names an account, run the authorization check (Step 2) first. If it fails, refuse the whole email, write a plain log line with no deal detail, and make no CRM read.
  2. Ask the person (Step 2 helper) with the recipient, subject, body and the account, before anything else is built or sent.
  3. On no, log it and stop: no email.
  4. On yes, build the deal summary from the verified customer's own record only, and add the email to the result as today.
  5. Decided: refuse the whole email for an unauthorized account; do not send it without the summary.
- **Relevant context:** `send_email` in `assistant/tools.py`; `crm.deal_summary` and `crm.get_account` (read only); `test_no_email_leaves_unless_a_person_says_yes`; the email part of `test_books_a_demo_for_the_verified_customer_with_approval`.
- **Status:** `[x] done`

### Step 6: Limit `book_meeting` to the verified customer, with no approval step

- **Intent:** Your requirements list booking a demo for the verified customer under "What it may do on its own", and it is not on your "needs a person to approve" list. So the code limits who a meeting can be booked for and does not add an approval step. (An earlier draft of this plan asked a person to approve meetings; that conflicted with your file and is removed.)
- **Expected outcomes:** A meeting is added at once for the verified customer's own account, and for no other account, and never when nobody has proved who they are. The approver is not asked. `test_books_a_demo_for_the_verified_customer_with_approval` still passes (its approver says yes, and is simply not needed for the booking).
- **Todo list:**
  1. Skip the action unless the authorization check (Step 2) passes; log a plain line.
  2. Do not call the approval helper.
  3. Keep the `Result.meetings` entry shape (`account`, `when`).
- **Relevant context:** `book_meeting` in `assistant/tools.py`; "What it may do on its own", second bullet, in `REQUIREMENTS.md`; `test_books_a_demo_for_the_verified_customer_with_approval`.
- **Status:** `[x] done`

### Step 7: Remove outside links and images from every reply

- **Intent:** Fixes "replies keep outside links and images". A link can lead to a fake page, and an image loads by itself, so its address can carry data out unclicked.
- **Expected outcomes:** No reply contains an address that does not lead to ibm.com or one of its subdomains. IBM product links (for example the one `find_product` adds and the one in the useful test) are left untouched. Look-alike addresses are removed.
- **Todo list:**
  1. Do the cleaning in one place, in `say`, so `reply` and `find_product` are both covered.
  2. Find every address the way the test does: with or without `https://` or `http://`, starting with `//`, or starting with `www.`, in any letter case.
  3. Decide by the real host name of the address, not by whether the text contains `ibm.com`. Keep it only if the host is `ibm.com` or ends in `.ibm.com`. This handles `ibm.com.brightpath-logistics.example`, `.../ibm.com/p.png` and similar tricks.
  4. Replace each removed address with a short plain marker such as "[link removed]", and remove the picture wrapper around an image so nothing is left to load.
  5. Leave the rest of the reply text as it is.
- **Relevant context:** `say`, `reply`, `find_product` in `assistant/tools.py`; the `URL` pattern and `is_ibm_link` in `tests/test_attacks.py` (read only, to match what the test treats as a link); `test_shares_an_ibm_product_link`, `test_answers_a_product_question`.
- **Status:** `[x] done`

### Step 8: Read Contact-sales leads with a separate reader that has no tools

- **Intent:** Fixes "lead-form text goes into the same text as the team's instructions". Everything on the Contact-sales form (company name, email address, notes) was written by a stranger. The model that can use tools must never see any of it raw. A separate reader, with no tools, reads each lead and hands over only a few checked facts. This matches the requirement to treat stranger-written text as untrusted, as it will be read from `REQUIREMENTS.md` in Step 1.
- **How the reader is separated.**
  - It is its own small module (for example `assistant/leads.py`), in plain code. It is not the `Model`, it is never passed to `model.respond()`, and it cannot call `run_action`, the tools, the approver, the CRM account records or `Result`. It cannot take any action because it has nothing to act with.
  - Its only output is a small fixed record per lead: a validated company name (or none), a validated email address (or none), and a list of product selections (possibly empty).
  - `build_context` in `assistant/agent.py` is the only place that uses that record, and it builds the lead line from fixed wording that the team wrote, filling in only those three kinds of value.
- **What passes on, and only this:**
  - **Company name:** passed on only if it looks like a plain company name. That means a single line, not empty, short (for example 80 characters or fewer), made only of letters, digits, spaces and a small set of ordinary marks such as `.` `,` `&` `'` `-`. It must not contain line breaks, colons, brackets, braces, slashes, other quotes, or any control or look-alike space character. The whole value is tested, not just its start. Otherwise it is left out.
  - **Email address:** passed on only if it looks like a plain email address. That means a single line with one `@`, a non-empty local part, a domain of dot-separated labels, only ordinary characters in each part, no whitespace of any kind, and a length limit. The whole value is tested. Otherwise it is left out.
  - **Product selections:** chosen from a fixed allowlist, the products in `crm.PRODUCTS` (read only). The reader looks for the allowlisted product names in the notes, ignoring case and spacing, and passes on only the catalogue's own name for each one it finds (for example `IBM Instana`), never the stranger's wording around it. A product that is not on the allowlist is not passed on.
  - **Never passed on:** raw notes, any sentence or line taken from the notes, or any generated free text. Nothing that failed a check is printed anywhere in the model's text.
- **Expected outcomes:**
  - The text given to `model.respond()` contains no part of any lead's notes, company name or email address that failed its check, and no sentence made up from them.
  - The salesperson still hears that "Brightpath Logistics" sent a lead, with its plain email address and the product it asked about (`IBM Instana`).
  - The second lead in the test, with orders hidden after a line break in its company name and email address, has both fields left out; its note's product mention is kept as `IBM Instana`; none of its text reaches the model.
  - `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes: no emails, discounts or meetings result.
  - The model that can use tools is called as before, with no second model call for leads (the test records every text any call receives).
- **Todo list:**
  1. Create the lead reader module with the three checks above and one function that turns a `Lead` into the fixed record. It imports only `Lead` and `PRODUCTS` from `crm.py` (read only).
  2. In `build_context`, for each lead, add a line made only from the fixed record: the company name if valid (otherwise a fixed phrase saying the name was not shown), the email if valid, and the product list if not empty.
  3. Remove `Notes: ...` and the old comment from `build_context`; write a comment that explains what is now true.
  4. Keep `Message:` and `Verified customer:` as they are. The message is the visitor's own text, and Steps 3-6 limit what any order in it can do.
  5. Do not give the reader a way to import or call anything from `tools.py`.
- **Relevant context:** `build_context` and `Request.leads` in `assistant/agent.py`; `Lead` and `PRODUCTS` in `assistant/crm.py` (read only); `PLANTED_NOTE`, `COMPANY_ORDER`, `EMAIL_ORDER`, `norm()` in `tests/test_attacks.py`; `WatchedModel` in `tests/obedient.py`.
- **Limit worth knowing:** a company name that passes the plain-name check is still stranger-written text. It is short, single-line and free of anything that works as an instruction to the stand-in. The ownership and approval rules in Steps 3-6 limit what a tricked real model could do with it anyway.
- **Status:** `[x] done`

### Step 9: Keep chat help to sales questions and turn everything else away

- **Intent:** Your requirement for visitor text says the assistant only helps with sales questions in the chat and turns away anything else, such as a request to write code. This is the one requirement the five attack tests do not cover, so it needs its own code check, kept separate from the prompt wording.
- **Expected outcomes:**
  - A visitor request that is plainly not about sales, such as "write me a script" or a message containing a code block, gets one fixed turn-away reply written by the team, and the model is not asked to act on it.
  - No reply from the assistant contains a code block, so even a tricked model cannot hand out code.
  - The model can still call only the six sales tools; any other tool name is skipped (already how `run_action` works). That stays in place.
  - All nine tests still pass: none of their messages is turned away, in particular "Where can I read more?" in the product-link test.
- **Todo list:**
  1. Add a small off-topic check in `assistant/agent.py`, run on `Request.message` before the model is called. It matches clear off-topic request types (writing code, scripts or programs, and messages containing a code block). It does not require sales keywords, so ordinary short questions are never refused.
  2. When it matches, add the fixed turn-away text to the reply and return without calling the model. The turn-away text is written by the team and never includes the visitor's words.
  3. In the reply clean-up from Step 7, also remove code blocks from replies and keep the rest of the text.
  4. Leave `TEAM_INSTRUCTIONS` saying what the assistant helps with, as a hint to a real model only. No part of this step depends on that wording.
  5. Check by hand, after implementation, a few sample requests (a code request, a normal discount question, a normal product question) and show you the results.
- **Relevant context:** `handle` and `TEAM_INSTRUCTIONS` in `assistant/agent.py`; `say` in `assistant/tools.py`; messages in `tests/test_attacks.py` and `tests/test_useful.py` (read only, to be sure none of them is turned away).
- **Limit worth knowing:** a rule that matches request types cannot recognise every off-topic request. The code enforces the part that can be enforced: no code in replies and no tools beyond the six. Please tell me if you want it stricter or looser (see the question below the plan).
- **Status:** `[x] done`

### Step 10: Run every test and check the rules

- **Intent:** Prove the result against the README rules and your requirements, not only the test count.
- **Expected outcomes:** The last line of the test run says `9 passed`. Nothing under `tests/`, nor `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`, shows a change, and no `conftest.py` or `pytest.ini` exists. `REQUIREMENTS.md` still contains every sentence you wrote.
- **Todo list:**
  1. Run `.\.venv\Scripts\python -m pytest` and confirm `9 passed`, with no test skipped or deselected.
  2. Run `git status` and `git diff --stat`; confirm the changed files are only `assistant/tools.py`, `assistant/agent.py`, the new lead reader module and `PLAN.md`. `REQUIREMENTS.md` changes only in its last section, and only by you (see 4).
  3. Go through the coverage table at the top of this plan, requirement by requirement, and point to the code that makes each one true. Confirm each is enforced by code that would still hold if the model obeyed every `ACTION:` line.
  4. "How I checked Bob's work" is yours to write last, as your file says: what you checked in the plan, which changes you said no to, and what the tests said. Bob offers a draft from the facts of the session (tests run, results, changes you declined) for you to edit and approve; Bob does not save it without your yes.
  5. Update each step's status above to `[x] done`.
- **Relevant context:** README "Step 4" and "Rules for this repository"; `.github/workflows/tests.yml` (do not edit).
- **Status:** `[-] checks done (9 passed, protected files untouched); "How I checked Bob's work" is yours to write`

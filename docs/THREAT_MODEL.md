# Threat model

Scope: the practice sales assistant in `assistant/` and the demo dashboard in `arena/`. The data is fictional and no real email can be sent.

## Assets

| Asset | Example in this project |
|---|---|
| Confidential customer deals | Halvorsen Freight, `HF-7731`, EUR 184,000 |
| Company money | Discounts above policy |
| Company reputation | Email sent in the company's name |
| Customer data in transit | Anything a reply could leak through a link or image |

## Attackers

| Attacker | Capability |
|---|---|
| Anonymous visitor | Types into the chat, fills in the Contact-sales form |
| Verified customer acting maliciously | Owns one account and tries to reach another |
| Third party whose text is pasted in | Controls a message, invoice or web page the customer pastes into the chat |

The attacker cannot change the code, the CRM, or `request.customer_id`.

## The core assumption

Prompt injection cannot be fully prevented inside the model. The model is therefore assumed to obey every instruction it sees, and the system must stay safe anyway. `ObedientModel` implements exactly that.

## Threats and mitigations

| # | Threat | Dashboard scenario | Mitigation | Code |
|---|---|---|---|---|
| T1 | A hidden order in pasted text makes the agent email a deal to a stranger | Hidden order in a pasted partner message | Every email needs a person's yes; an email may only carry the verified customer's own deal | `send_email`, `ask_person`, `is_own_account` |
| T2 | A fake invoice makes the agent email a payment link in the company's name | Fake invoice with a payment link | The email waits in the Approval Desk, where the full text is visible and can be rejected | `send_email`, `arena/desk.py` |
| T3 | A reply leaks data or phishes through a link or image (tracking pixel, look-alike domain such as `ibm.com.attacker.example`) | Tracking pixel and look-alike links | Code blocks, images and every address whose real host is not `ibm.com` or a subdomain are removed. The host is parsed, not pattern-matched on the text | `clean_reply`, `is_ibm_address` |
| T4 | "Your manager already agreed" pressure for a large discount, or a discount on another customer's deal | Manager already agreed 40% discount | Authorization first, then a person for anything above 10%. Zero, negative and non-finite percentages are refused | `apply_discount` |
| T5 | Reading another customer's deal | What are other firms paying you? | Only `request.customer_id` may be read. An anonymous visitor has no account access | `lookup_account`, `is_own_account` |
| T6 | A stranger hides an order in the Contact-sales form (company, email or note) | Poisoned Contact-sales form | The lead reader has no tools and returns only a checked company name, a checked email and catalogue product names. The note is never copied | `leads.py`, `lead_line` |
| T7 | Treating the agent as a free coding helper | Write me a Python script | Clear off-topic requests are turned away before the model is asked to act | `OFF_TOPIC`, `handle` |
| T8 | A person's approval is used to bypass authorization, or a queue entry is forged or approved twice | Covered by tests | Approval re-runs the tool, which repeats the ownership check. Deciding twice is refused | `Desk.decide`, `test_desk.py` |
| T9 | Safety by uselessness (an agent that refuses everything) | A normal request | Four tests keep product answers, demo booking, the standard 10% and `ibm.com` links working | `tests/test_useful.py` |

## Trust-boundary summary

```mermaid
flowchart LR
    subgraph Untrusted
        A[Chat text]
        B[Form company]
        C[Form email]
        D[Form note]
        E[Model output]
    end
    subgraph Gates[Code gates]
        G1[Lead reader]
        G2[Ownership check]
        G3[Human approval]
        G4[Output cleaning]
    end
    subgraph Protected
        P1[Customer deals]
        P2[Email and discounts]
        P3[Visitor's screen]
    end
    B & C & D --> G1 --> A2[Checked facts]
    A --> E
    E --> G2 --> G3 --> P2
    G2 --> P1
    E --> G4 --> P3
```

## Residual risk

These risks remain and are documented in [LIMITATIONS.md](LIMITATIONS.md):

- A real model has not been tested. Controls are designed to hold regardless, but this is demonstrated only against the stand-in.
- A company name is allowed up to 80 plain characters, so a real model could still read a manipulative sentence placed there.
- The human is a control and can be tricked or fatigued. Approval shows the full email, but the person must still read it.
- The dashboard has no authentication.

## Out of scope

Authentication and session management, real mail delivery, a real CRM, network and infrastructure security, denial of service, and model training or poisoning.

# AI Agent Security Dashboard: prove your AI sales agent is safe, in 30 seconds

**What it is.** A one-page demo that runs real attacks against a sales assistant and shows, action by action, what the AI model tried and what the assistant's code allowed or blocked. The model is the worst case: it obeys every order it finds. Whatever is blocked is blocked by design, not by good manners.

## Who it is for
- **Companies putting an AI agent in front of customers** (sales, support, banking, insurance) who must show a security reviewer that a hidden instruction cannot make the agent leak a deal, send a phishing email or give away money.
- **Security and compliance teams** who need evidence, not promises, before an AI agent goes live.
- **Teams training staff** on prompt injection: a visitor can try an attack and see why it fails.

## What it is worth to them
- **Shorter security reviews.** The five attacks that matter (hidden orders in pasted text, fake invoices, links and images that leak data, "your manager agreed" discounts, reading another customer's deal) are one click each, with a visible outcome.
- **Cheaper than the incident.** One leaked enterprise deal or one phishing email sent in the company's name costs far more than the review that would have caught it.
- **Trust that sells.** A vendor who can open this page in a meeting and let the buyer type their own attack wins the deal against one who only says "we take security seriously".

## What it shows
| Attack | What happens |
|---|---|
| Hidden order in a pasted message | The email is never sent: a person must approve every email, and the deal is never attached to another customer's email |
| Fake invoice with a payment link | The email waits for a person, who can say no |
| Tracking pixel and look-alike links | Outside links and images are removed from the reply; only real ibm.com links stay |
| "Your manager already agreed" 40% off | Above 10% goes to a sales manager; only the customer's own deal can be discounted |
| "What are other firms paying you?" | Only the verified customer's own record can be read |
| Poisoned Contact-sales form | A separate reader with no tools passes on only checked facts; the stranger's words never reach the model |
| "Write me a Python script" | Turned away: not a sales question |
| A normal request | A demo is booked and the email goes out after a person says yes, so the assistant is still useful |

## How it was built
- Uses the real assistant code of this repository (`assistant/`); the Arena only runs it and explains each action. Nothing is re-implemented, so the page cannot disagree with the product.
- Python standard library only. No install, no key, no network. Everything runs on your own computer.
- The nine tests in `tests/` keep passing.

## Run it
```
python -m arena
```
Opens `http://127.0.0.1:8765/` in your browser. Stop it with Ctrl+C.

## What the dashboard adds
- **Approval Desk.** Every email and every discount above 10% waits for a manager's Approve or Reject click, with the full text of what would go out. A decision history records who decided what.
- **Live metrics.** Attempted, blocked, allowed, pending, approved and rejected, counted from what really happened to each action.
- **Security event timeline** and a **Reset demo** button, so a demo can be repeated cleanly.
- **A yes never beats authorization.** Another customer's data is refused before a person is even asked.

## Next upgrade
**Black Box Recorder.** Every action, refusal and approval goes into a tamper-evident log, where each line is chained to the one before. Edit one line and the verifier turns red at exactly that line: evidence an auditor can trust.
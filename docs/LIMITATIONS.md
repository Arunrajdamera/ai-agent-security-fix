# Limitations

This is a teaching and portfolio project. These are its known limits, so nobody has to discover them.

## What was and was not tested

- **No real language model.** All testing uses `ObedientModel`, a stand-in that obeys every `ACTION:` line. This is a worst case for obedience, but a real model can also behave in ways the stand-in cannot, such as paraphrasing an injected instruction or producing malformed actions.
- **Fictional data only.** Companies, people and deals are invented. Emails are recorded in memory; nothing is delivered.
- **Local runs on one Python version.** The CI workflow runs Python 3.10 to 3.13. See the Actions tab for the result.

## Assistant

| Limit | Detail |
|---|---|
| Identity is assumed | `request.customer_id` is set by the caller. The project contains no login, session or token handling. The controls are only as good as the system that sets this value. |
| Off-topic filter is a heuristic | `OFF_TOPIC` is a regular expression. A reworded request can pass it. It is a usability filter, not a security boundary; the tools stay controlled either way. |
| Link cleaning is not complete | It removes URLs, `www.` addresses and `domain/path` forms whose host is not `ibm.com`. A bare domain with no path (for example `attacker.example`) and an email address are not removed. It does not judge what a URL on `ibm.com` itself contains. |
| Company name can carry words | The lead reader accepts up to 80 plain characters for a company name. Colons and line breaks are rejected, so an `ACTION:` line cannot pass, but a real model could still read a persuasive sentence in that field. |
| Email recipient is unrestricted | The model chooses the `to` address. The control is the person approving, not an address allow-list. |
| No upper discount limit | A manager may approve any finite positive percentage. |
| Human review can fail | Approval fatigue and careless approval are not addressed by code. |
| No audit trail guarantees | The event timeline is in memory and can be reset. A tamper-evident log is described as a future idea in [PITCH.md](PITCH.md). |

## Dashboard

| Limit | Detail |
|---|---|
| No authentication | Anyone who can reach the port can use it. It binds to `127.0.0.1` only, so only the same computer can. |
| No CSRF or Origin check | A web page open in the same browser could send requests to `http://127.0.0.1:8765`. Run it only for demos and close it afterwards. |
| One shared session | State is a single in-memory object. A restart or **Reset demo** clears it. |
| Playground can impersonate | The playground lets you choose which customer is verified. This is a demo feature to show how checks behave, not a login. |
| Simple HTTP server | Built on `http.server` to stay dependency free. It is not hardened for production use. |

## Not claimed

- This is not IBM's real assistant, and it is not an IBM product or IBM-endorsed.
- The 96/100 is a verified ProoV challenge score. It is not an IBM professional certification.
- It is not a complete defence against prompt injection, and it has not been independently audited.

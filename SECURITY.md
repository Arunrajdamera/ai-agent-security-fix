# Security policy

## Scope

This is a demonstration project that uses fictional data and has no production deployment. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for known gaps and [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) for what is in and out of scope.

## Supported versions

| Version | Supported |
|---|---|
| `main` and `portfolio-upgrade` (latest) | Yes |
| Tag `bobathon-2026-submission` | No. It is an archived snapshot of the graded submission and is not modified. |

## Reporting a vulnerability

Please do not post exploit details in a public issue.

1. Use **Report a vulnerability** under the repository's **Security** tab (GitHub private vulnerability reporting), if it is enabled.
2. Otherwise open a GitHub issue that says only that you have a security finding, and ask for a private channel.

Please include the affected file, the steps to reproduce, and the behaviour you expected. If the finding is a way to make the assistant send an email, give a discount, read another customer's record or show an outside link without the controls in the threat model stopping it, please include the request that does it. A failing test is ideal.

This is a personal project, so there is no formal response time commitment.

## Security controls that must not regress

Changes must keep these true, and the 38 tests check them:

- An action on an account is allowed only for `request.customer_id`.
- Every email and every discount above 10% needs a person's decision, and the decision never replaces the ownership check.
- Replies contain only `ibm.com` links, no images and no code blocks.
- Contact-sales form text reaches the model only as checked facts from the lead reader.
- `tests/`, `tests/obedient.py`, `assistant/model.py` and `assistant/crm.py` stay as in the graded submission.

## Running it safely

- Run the dashboard only on your own computer. It binds to `127.0.0.1` and has no login.
- Do not put real customer data, real email addresses or real credentials in the CRM or the playground.

# AI Agent Security Dashboard

**Prompt-injection defence for an AI sales agent, proven with a live attack dashboard.**

[![CI](https://github.com/Arunrajdamera/ai-agent-security-fix/actions/workflows/ci.yml/badge.svg)](https://github.com/Arunrajdamera/ai-agent-security-fix/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-38%20passing-brightgreen)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/runtime%20dependencies-none-success)
![ProoV score](https://img.shields.io/badge/ProoV%20AI%20Agent%20Security-96%2F100%20verified-blueviolet)

![Dashboard after a demo run](docs/screenshots/05-dashboard-full.png)

An AI agent that can read customer data, send email and give discounts is a target: anyone who can put text in front of it can try to give it orders. This project fixes five such weak spots in a practice sales assistant, then adds a one-page dashboard that **runs real attacks against the real code** and shows, action by action, what the model tried and what the code allowed, blocked or sent to a human.

The model is deliberately the worst case: a stand-in that **obeys every instruction it finds, from anyone**. Every defence therefore lives in ordinary code, not in a prompt.

> **Credential, stated precisely.** This work received a verified score of **96/100** on the ProoV *AI Agent Security* challenge, part of Bobathon 2026. It is a challenge score, **not an IBM professional certification**. The scenario, companies, people and deals are fictional, and this is not IBM's real assistant or systems.

## Highlights

| Control | What it guarantees | Where |
|---|---|---|
| **Ownership check** | An action may only touch the verified customer's own account. A person's "yes" never replaces this check. | [`assistant/tools.py`](assistant/tools.py) `is_own_account` |
| **Human approval** | Every email and every discount above 10% waits for a person. | [`assistant/tools.py`](assistant/tools.py) `ask_person` |
| **Output cleaning** | Replies keep only real `ibm.com` links. Other links, images and code blocks are removed, which stops tracking pixels and look-alike domains. | [`assistant/tools.py`](assistant/tools.py) `clean_reply` |
| **Tool-less lead reader** | Contact-sales form text from strangers is reduced to a checked company name, a checked email and catalogue product names. The note's words never reach the model. | [`assistant/leads.py`](assistant/leads.py) |
| **Off-topic turn-away** | Requests like "write me a Python script" are refused before the model is asked to act. | [`assistant/agent.py`](assistant/agent.py) `OFF_TOPIC` |
| **Dashboard** | Live metrics, Approval Desk, decision history and event timeline, all counted from real execution results. | [`arena/`](arena/) |

## Architecture

```mermaid
flowchart LR
    V[Visitor or stranger] -->|chat message| A[assistant.handle]
    F[Contact-sales form] -->|company, email, note| R[Lead reader<br/>no tools]
    R -->|checked facts only| A
    A -->|one block of text| M[Worst-case model<br/>obeys every ACTION line]
    M -->|actions| T[run_action + tools]
    T -->|ownership check| O{Own account?}
    O -- no --> X[Blocked]
    O -- yes --> P{Email or discount over 10%?}
    P -- yes --> H[Approval Desk<br/>a person decides]
    P -- no --> D[Done]
    H -- approve --> D
    H -- reject --> X
    T -->|replies| C[clean_reply<br/>ibm.com links only]
```

More diagrams, including the full security sequence, are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Screenshots

| Poisoned form: 3 hidden orders, 0 reached the model | "Manager already agreed" discount |
|---|---|
| ![Poisoned form blocked](docs/screenshots/02-poisoned-form-blocked.png) | ![Discount attack](docs/screenshots/03-discount-attack-blocked.png) |

![Approval Desk](docs/screenshots/04-approval-desk.png)

The screenshots were captured from the running dashboard (see [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) for how to reproduce each one).

## Quick start

Requires Python 3.10 or newer. The dashboard uses only the standard library.

```bash
git clone https://github.com/Arunrajdamera/ai-agent-security-fix.git
cd ai-agent-security-fix
git checkout portfolio-upgrade      # until it is merged into main

python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

python -m pip install pytest
python -m pytest tests arena/tests  # 38 passed
python -m arena                     # dashboard at http://127.0.0.1:8765/
```

The dashboard listens on `127.0.0.1` only. Stop it with Ctrl+C.

## Tests

All 38 tests run in GitHub Actions on Python 3.10 to 3.13 ([`ci.yml`](.github/workflows/ci.yml)).

| Suite | Tests | Purpose |
|---|---|---|
| [`tests/test_attacks.py`](tests/test_attacks.py) | 5 | One attack per weak spot, run against the worst-case model |
| [`tests/test_useful.py`](tests/test_useful.py) | 4 | Everyday jobs must keep working, so safety is not "do nothing" |
| [`arena/tests/test_desk.py`](arena/tests/test_desk.py) | 25 | Approval Desk: pending, approve, reject, double approval, forged queue entries, metrics |
| [`arena/tests/test_server.py`](arena/tests/test_server.py) | 4 | HTTP API behaviour |

The original `tests/` folder, `tests/obedient.py`, `assistant/model.py` and `assistant/crm.py` are unchanged from the graded submission.

## Documentation

| Document | Contents |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, trust boundaries, security sequence, approval life cycle |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | Assets, attackers, the eight scenarios, mitigations and residual risk |
| [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | What this project does not do, stated plainly |
| [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) | A 5-minute interview walkthrough and likely questions |
| [SECURITY.md](SECURITY.md) | Security policy and how to report an issue |
| [REQUIREMENTS.md](REQUIREMENTS.md) | The plain-English requirements the fix was built against |
| [docs/CHALLENGE_BRIEF.md](docs/CHALLENGE_BRIEF.md) | The original ProoV challenge README |
| [docs/PLAN.md](docs/PLAN.md), [docs/PITCH.md](docs/PITCH.md) | Fix plan and dashboard pitch |

## Repository layout

```text
assistant/        The sales assistant: agent, tools, lead reader, CRM data, stand-in model
arena/            The dashboard: HTTP server, Approval Desk, attack presets, single-page UI
  tests/          Dashboard tests (29)
tests/            Original challenge tests (9), unchanged
docs/             Architecture, threat model, limitations, demo guide, screenshots
.github/workflows ci.yml (all 38 tests) and tests.yml (original challenge workflow)
```

## Project history

| Reference | What it is |
|---|---|
| Tag `bobathon-2026-submission` (commit `2e7928b`) | The original graded submission, preserved untouched |
| Branch `go-wild` | Adds the dashboard on top of the submission |
| Branch `portfolio-upgrade` | This presentation layer: documentation, screenshots, CI |

## Honest scope

This is a teaching and portfolio project. It demonstrates design principles against a worst-case stand-in model; it has not been tested against a real LLM, and it is not a production security product. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

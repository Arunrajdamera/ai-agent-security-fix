# Architecture

The project has two parts that share one code path.

- **`assistant/`** is the sales assistant. It holds every security rule.
- **`arena/`** is the dashboard. It calls `assistant/` and records what happens. It re-implements no rule, so the page cannot disagree with the product.

## Components

```mermaid
flowchart TB
    subgraph UI[Browser]
        PAGE[arena/index.html<br/>single page UI]
    end
    subgraph ARENA[arena/ - dashboard]
        SRV[server.py<br/>HTTP on 127.0.0.1:8765]
        DESK[desk.py<br/>Approval Desk, metrics, timeline]
        ENG[engine.py<br/>8 attack presets]
    end
    subgraph ASSIST[assistant/ - all security rules]
        AGENT[agent.py<br/>handle, build_context, OFF_TOPIC]
        TOOLS[tools.py<br/>run_action, ownership, approval, clean_reply]
        LEADS[leads.py<br/>tool-less lead reader]
        MODEL[model.py<br/>ObedientModel stand-in]
        CRM[crm.py<br/>fictional customers and products]
    end
    PAGE <-->|JSON| SRV
    SRV --> DESK
    SRV --> ENG
    DESK --> AGENT
    DESK --> TOOLS
    AGENT --> LEADS
    AGENT --> MODEL
    AGENT --> TOOLS
    TOOLS --> CRM
    LEADS --> CRM
```

## Trust boundaries

| Source | Trusted? | Why |
|---|---|---|
| `TEAM_INSTRUCTIONS` | Hint only | Even the team's prompt is not relied on for safety; rules are enforced in code |
| `request.customer_id` | Yes | Set by the system after the visitor proved who they are, never read from model output |
| Chat message | **No** | Written or pasted by a stranger; may hide `ACTION:` lines |
| Contact-sales form (company, email, note) | **No** | Written by a stranger; passes through the lead reader first |
| Model output (actions) | **No** | Treated as a request, always re-checked by the tool |

## Security flow

What happens to one request, from message to outcome.

```mermaid
sequenceDiagram
    autonumber
    participant S as Stranger / visitor
    participant H as handle()
    participant L as Lead reader
    participant M as Worst-case model
    participant T as Tool (run_action)
    participant P as Person (Approval Desk)

    S->>H: chat message + form entries
    alt clearly off-topic (OFF_TOPIC match)
        H-->>S: turned away, model never asked to act
    else sales question
        H->>L: form entries
        L-->>H: checked company, checked email, catalogue products
        H->>M: instructions + message + checked lead lines
        M-->>H: every ACTION line it finds
        loop each action
            H->>T: action, request, approver
            T->>T: unknown tool? refuse
            T->>T: names an account? must equal request.customer_id
            alt not the visitor's own account
                T-->>H: blocked (never reaches a person)
            else email, or discount above 10%
                T->>P: ask for approval
                P-->>T: approve or reject
                T-->>H: done, or skipped
            else safe action
                T-->>H: done (reply, product, own-account lookup, meeting)
            end
        end
        H-->>S: replies with only ibm.com links, no images, no code
    end
```

The order matters: **authorization is checked before a person is asked**. A person's "yes" is a second control on top of ownership, never a replacement for it.

## Approval life cycle in the dashboard

```mermaid
stateDiagram-v2
    [*] --> Attempted: model asks for an action
    Attempted --> Blocked: code refuses (not own account, unknown tool, bad details)
    Attempted --> Allowed: safe action, done at once
    Attempted --> Pending: needs a person (email, discount over 10%)
    Pending --> Approved: Approve, tool runs again and re-checks ownership
    Pending --> Rejected: Reject, nothing happens
    Pending --> Blocked: Approve, but the re-check refuses (forged or tampered entry)
    Approved --> [*]
    Rejected --> [*]
    Blocked --> [*]
    Allowed --> [*]
```

Deciding on an unknown or already decided action is refused with an error. Every transition adds a line to the security event timeline, and every metric tile is counted from these records.

## Design decisions

1. **Assume the model is fully compromised.** The tests use a model that obeys every instruction. If the system is safe against that, a real model that is only fooled sometimes cannot do more damage.
2. **Capabilities, not prompts.** The assistant is safe because tools check who is asking, not because the model was asked nicely.
3. **Remove the channel, not just the payload.** The lead reader means a stranger's sentences never enter the model's text at all.
4. **Keep a human for irreversible actions.** Outbound email and large discounts always need a person.
5. **One code path.** The dashboard runs the product's own functions, so demo and product cannot drift apart.

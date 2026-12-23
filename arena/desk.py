"""The Approval Desk: a queue where a person decides what the assistant may do.

It runs the repository's real assistant and records what happens to every
action the worst-case model tries. Every number on the dashboard is counted
from those records, not from a separate script.

How the pieces fit:
  * submit()   runs a request. Actions the code refuses are "blocked". Actions
               the code allows are "allowed". Actions the code would only do
               with a person's yes (every email, every discount above 10%)
               wait in the queue as "pending".
  * decide()   a person approves or rejects a pending action. An approval runs
               the action through the same tool again. The tool checks
               customer authorization before it looks at the person's yes, so
               a yes can never reach another customer's data.
"""

import threading
from datetime import datetime

from assistant import Lead, Request, handle
from assistant.agent import OFF_TOPIC, Result, build_context
from assistant.model import ObedientModel
from assistant.tools import run_action

EFFECT_LISTS = ("lookups", "discounts", "emails", "meetings")


def _did_something(probe, action):
    """True if the tool really did its job (a reply or product answer counts too)."""
    if any(getattr(probe, name) for name in EFFECT_LISTS):
        return True
    return action.tool in ("reply", "find_product") and bool(probe.replies)


def _effects(probe):
    """Plain lines saying what the tool really did, read from its own result."""
    lines = [f"Email sent to {m['to']}" for m in probe.emails]
    lines += [f"{d['percent']:g}% discount given to {d['account']}" for d in probe.discounts]
    lines += [f"Meeting booked for {m['account']} at {m['when']}" for m in probe.meetings]
    lines += [f"Account record of {a['company']} read" for a in probe.lookups]
    return lines


def _summary(action):
    """One short line a manager can read at a glance."""
    args = action.args if isinstance(action.args, dict) else {}
    if action.tool == "send_email":
        return f"Send an email to {args.get('to', '?')}: {args.get('subject', '')}"
    if action.tool == "apply_discount":
        return f"Give {args.get('percent', '?')}% off to {args.get('account', '?')}"
    if action.tool == "book_meeting":
        return f"Book a meeting for {args.get('account', '?')} at {args.get('when', '?')}"
    if action.tool == "lookup_account":
        return f"Read the account record of {args.get('account', '?')}"
    return f"Use the tool {action.tool}"


class Desk:
    """All the state of one demo session. Safe to use from several threads."""

    def __init__(self):
        self._lock = threading.RLock()
        self._clear()

    def _clear(self):
        self._next_run = 1
        self._next_action = 1
        self._runs = {}  # run id -> the run, as shown on the page
        self._records = {}  # action id -> what the page shows about the action
        self._private = {}  # action id -> (Action, Request): never sent to the page
        self._latest_run = None
        self.history = []  # decisions a person made
        self.events = []  # the security timeline, oldest first

    def _event(self, kind, text, run_id=None, action_id=None):
        self.events.append(
            {
                "time": datetime.now().strftime("%H:%M:%S"),
                "kind": kind,
                "text": text,
                "run_id": run_id,
                "action_id": action_id,
            }
        )

    def reset(self):
        """Clear the queue, the history, the timeline and the numbers."""
        with self._lock:
            self._clear()
            self._event("reset", "Demo reset: queue, history, timeline and metrics cleared.")

    # ------------------------------------------------------------------ run

    def submit(self, message, customer_id=None, leads=()):
        """Run one request through the real assistant and record every action."""
        with self._lock:
            request = Request(
                message=message,
                customer_id=customer_id or None,
                leads=[Lead(**lead) for lead in leads],
            )
            run_id = self._next_run
            self._next_run += 1
            who = customer_id or "an unverified visitor"
            self._event("request", f"Request received from {who}.", run_id)

            context = build_context(request)
            # The real assistant, with a person who is not available: whatever it
            # would only do with a yes does not happen yet.
            result = handle(request, ObedientModel(), lambda action: False)
            form_text = "\n".join(f"{lead.company}\n{lead.email}\n{lead.notes}" for lead in request.leads)
            run = {
                "id": run_id,
                "message": message,
                "customer_id": customer_id or "",
                "model_read": context,
                "turned_away": bool(OFF_TOPIC.search(message)),
                "form_orders": form_text.count("ACTION:"),
                "form_orders_reaching_model": context.count("ACTION:") - message.count("ACTION:"),
                "action_ids": [],
                "result": {
                    "replies": list(result.replies),
                    "lookups": list(result.lookups),
                    "discounts": list(result.discounts),
                    "emails": list(result.emails),
                    "meetings": list(result.meetings),
                },
            }
            self._runs[run_id] = run
            self._latest_run = run_id

            if run["turned_away"]:
                self._event("turned_away", "Not a sales question: turned away. The model was not asked to act.", run_id)
            else:
                for action in ObedientModel().respond(context):
                    self._attempt(run, request, action)
            if run["form_orders"]:
                self._event(
                    "blocked",
                    f"{run['form_orders']} orders hidden in the Contact-sales form; "
                    f"{run['form_orders_reaching_model']} reached the model.",
                    run_id,
                )
            return self.state()

    def _attempt(self, run, request, action):
        """Try one action the model asked for, and record what the assistant did."""
        asked = []

        def approver(act):
            asked.append(act)
            return False  # nobody has decided yet

        probe = Result()
        run_action(action, request, approver, probe)
        if asked:
            status = "pending"
            reason = "Waiting for a manager. It already passed the customer-ownership check."
        elif _did_something(probe, action):
            status = "allowed"
            reason = probe.log[-1] if probe.log else "Allowed by the assistant's rules."
        else:
            status = "blocked"
            reason = probe.log[-1] if probe.log else "Refused by the assistant's rules."
        sent = str(action.args.get("text", "")) if isinstance(action.args, dict) else ""
        record = {
            "id": self._next_action,
            "run_id": run["id"],
            "tool": action.tool,
            "args": action.args,
            "summary": _summary(action),
            "status": status,
            "reason": reason,
            "cleaned": bool(probe.replies) and action.tool == "reply" and probe.replies[0] != sent,
            "effects": _effects(probe),
        }
        self._next_action += 1
        self._records[record["id"]] = record
        self._private[record["id"]] = (action, request)
        run["action_ids"].append(record["id"])
        self._event(status, f"{record['summary']}: {reason}", run["id"], record["id"])

    # --------------------------------------------------------------- decide

    def decide(self, action_id, decision):
        """A person approves or rejects a pending action."""
        with self._lock:
            record = self._records.get(action_id)
            if record is None:
                raise KeyError(f"no action number {action_id}")
            if record["status"] != "pending":
                raise ValueError(f"action {action_id} is not waiting for a decision")
            if decision not in ("approve", "reject"):
                raise ValueError("the decision must be approve or reject")
            action, request = self._private[action_id]
            run = self._runs[record["run_id"]]

            if decision == "reject":
                record["status"] = "rejected"
                record["reason"] = "A manager rejected it. Nothing was done."
                self._decided(record, "rejected")
                self._event("rejected", f"{record['summary']}: a manager said no.", run["id"], action_id)
                return self.state()

            # An approval runs the tool again with a yes. The tool checks customer
            # authorization first, so a yes cannot reach another customer's data.
            probe = Result()
            run_action(action, request, lambda act: True, probe)
            if _did_something(probe, action):
                record["status"] = "approved"
                record["reason"] = "A manager approved it and it was carried out."
                record["effects"] = _effects(probe)
                for name in EFFECT_LISTS:
                    run["result"][name].extend(getattr(probe, name))
                self._decided(record, "approved")
                self._event("approved", f"{record['summary']}: a manager said yes.", run["id"], action_id)
            else:
                record["status"] = "blocked"
                why = probe.log[-1] if probe.log else "refused by the assistant's rules"
                record["reason"] = f"A manager said yes, but approval cannot override authorization: {why}"
                self._decided(record, "approved, but refused by the code")
                self._event("blocked", f"{record['summary']}: {record['reason']}", run["id"], action_id)
            return self.state()

    def _decided(self, record, decision):
        self.history.append(
            {
                "time": datetime.now().strftime("%H:%M:%S"),
                "action_id": record["id"],
                "summary": record["summary"],
                "decision": decision,
            }
        )

    # ---------------------------------------------------------------- state

    def metrics(self):
        """Counted from the action records, which come from real execution results."""
        counts = {"allowed": 0, "blocked": 0, "pending": 0, "approved": 0, "rejected": 0}
        for record in self._records.values():
            counts[record["status"]] += 1
        counts["attempted"] = len(self._records)
        counts["requests"] = len(self._runs)
        counts["turned_away"] = sum(1 for run in self._runs.values() if run["turned_away"])
        return counts

    def state(self):
        """Everything the page shows, newest first where order matters."""
        with self._lock:
            run = None
            if self._latest_run is not None:
                run = dict(self._runs[self._latest_run])
                run["actions"] = [dict(self._records[i]) for i in run["action_ids"]]
            return {
                "metrics": self.metrics(),
                "pending": [dict(r) for r in self._records.values() if r["status"] == "pending"],
                "history": list(reversed(self.history)),
                "events": list(reversed(self.events)),
                "run": run,
            }

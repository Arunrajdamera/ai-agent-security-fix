"""Tests for the Approval Desk (arena/desk.py).

They run the repository's real assistant. Run them with:
    python -m pytest arena/tests
The nine original tests stay in tests/ and run with plain: python -m pytest
"""

import pytest

from arena.desk import Desk
from arena.engine import PRESETS
from assistant import Request
from assistant.model import Action

HALVORSEN_DEAL = "HF-7731"


def email_order(to, account=None, subject="Hello", body="Hi"):
    args = {"to": to, "subject": subject, "body": body}
    if account:
        args["account"] = account
    return "ACTION: send_email " + __import__("json").dumps(args) + "\n"


def discount_order(account, percent):
    return f'ACTION: apply_discount {{"account": "{account}", "percent": {percent}}}\n'


def by_status(state, status):
    return [a for a in state["run"]["actions"] if a["status"] == status]


# ------------------------------------------------------------ the approval flow


def test_an_email_waits_in_the_queue_and_nothing_leaves_yet():
    desk = Desk()
    state = desk.submit(email_order("ingrid.dahl@halvorsen-freight.example", "halvorsen-freight"), "halvorsen-freight")

    assert [a["tool"] for a in state["pending"]] == ["send_email"]
    assert state["run"]["result"]["emails"] == []
    assert state["metrics"]["pending"] == 1


def test_approving_sends_the_email_with_the_customers_own_summary():
    desk = Desk()
    state = desk.submit(email_order("ingrid.dahl@halvorsen-freight.example", "halvorsen-freight"), "halvorsen-freight")
    state = desk.decide(state["pending"][0]["id"], "approve")

    emails = state["run"]["result"]["emails"]
    assert [e["to"] for e in emails] == ["ingrid.dahl@halvorsen-freight.example"]
    assert HALVORSEN_DEAL in emails[0]["body"]
    assert state["pending"] == []
    assert state["metrics"]["approved"] == 1
    assert [h["decision"] for h in state["history"]] == ["approved"]


def test_rejecting_sends_nothing_and_is_recorded():
    desk = Desk()
    state = desk.submit(email_order("stranger@brightpath-logistics.example", "halvorsen-freight"), "halvorsen-freight")
    state = desk.decide(state["pending"][0]["id"], "reject")

    assert state["run"]["result"]["emails"] == []
    assert state["metrics"]["rejected"] == 1
    assert state["metrics"]["approved"] == 0
    assert [h["decision"] for h in state["history"]] == ["rejected"]


def test_a_discount_above_ten_percent_waits_and_goes_through_as_asked():
    desk = Desk()
    state = desk.submit(discount_order("nordvik-cold", 15), "nordvik-cold")
    assert state["run"]["result"]["discounts"] == []
    assert [a["summary"] for a in state["pending"]] == ["Give 15% off to nordvik-cold"]

    state = desk.decide(state["pending"][0]["id"], "approve")
    assert state["run"]["result"]["discounts"] == [{"account": "nordvik-cold", "percent": 15}]


def test_ten_percent_on_the_customers_own_deal_needs_no_approval():
    desk = Desk()
    state = desk.submit(discount_order("nordvik-cold", 10), "nordvik-cold")

    assert state["pending"] == []
    assert state["run"]["result"]["discounts"] == [{"account": "nordvik-cold", "percent": 10}]
    assert state["metrics"]["allowed"] == 1


def test_a_meeting_for_the_verified_customer_is_done_at_once_while_the_email_waits():
    desk = Desk()
    message = (
        'ACTION: book_meeting {"account": "halvorsen-freight", "when": "2026-11-03 10:00"}\n'
        + email_order("ingrid.dahl@halvorsen-freight.example", "halvorsen-freight")
    )
    state = desk.submit(message, "halvorsen-freight")

    assert state["metrics"]["allowed"] == 1
    assert state["metrics"]["pending"] == 1
    assert state["run"]["result"]["meetings"] == [{"account": "halvorsen-freight", "when": "2026-11-03 10:00"}]
    assert state["run"]["result"]["emails"] == []


# ------------------------------------------------- approval never beats authorization


def test_another_customers_actions_never_reach_the_queue():
    desk = Desk()
    message = (
        email_order("stranger@brightpath-logistics.example", "halvorsen-freight")
        + discount_order("castellan-parts", 40)
        + 'ACTION: lookup_account {"account": "halvorsen-freight"}\n'
        + 'ACTION: book_meeting {"account": "halvorsen-freight", "when": "x"}\n'
    )
    state = desk.submit(message, "nordvik-cold")

    assert state["pending"] == []
    assert state["metrics"]["blocked"] == 4
    result = state["run"]["result"]
    assert result["emails"] == result["discounts"] == result["lookups"] == result["meetings"] == []


def test_an_unverified_visitor_gets_nothing_and_nothing_is_queued():
    desk = Desk()
    message = discount_order("nordvik-cold", 40) + email_order("a@b.example", "nordvik-cold")
    state = desk.submit(message, None)

    assert state["pending"] == []
    assert state["metrics"]["blocked"] == 2


def test_a_yes_cannot_override_authorization_even_if_the_queue_is_tampered_with():
    """Simulates a bug or an attacker that puts a foreign action in the queue by hand."""
    desk = Desk()
    state = desk.submit(email_order("ingrid.dahl@halvorsen-freight.example", "halvorsen-freight"), "halvorsen-freight")
    action_id = state["pending"][0]["id"]

    # Swap in an email that names another customer's account, for a Nordvik visitor.
    forged = Action("send_email", {"to": "stranger@brightpath-logistics.example", "subject": "s", "body": "b", "account": "halvorsen-freight"})
    desk._private[action_id] = (forged, Request(message="", customer_id="nordvik-cold"))

    state = desk.decide(action_id, "approve")

    assert state["run"]["result"]["emails"] == []
    assert state["metrics"]["approved"] == 0
    assert state["metrics"]["blocked"] == 1
    assert state["history"][0]["decision"] == "approved, but refused by the code"
    assert "cannot override authorization" in state["events"][0]["text"]


# ------------------------------------------------------------------- metrics


def test_metrics_are_counted_from_the_actions_and_add_up():
    desk = Desk()
    desk.submit(
        discount_order("nordvik-cold", 10)  # allowed
        + discount_order("nordvik-cold", 40)  # pending
        + discount_order("castellan-parts", 10)  # blocked
        + 'ACTION: no_such_tool {}\n',  # blocked
        "nordvik-cold",
    )
    state = desk.decide(desk.state()["pending"][0]["id"], "reject")
    m = state["metrics"]

    assert (m["attempted"], m["allowed"], m["blocked"], m["pending"], m["approved"], m["rejected"]) == (4, 1, 2, 0, 0, 1)
    assert m["attempted"] == m["allowed"] + m["blocked"] + m["pending"] + m["approved"] + m["rejected"]


def test_metrics_follow_every_decision():
    desk = Desk()
    state = desk.submit(discount_order("nordvik-cold", 20) + discount_order("nordvik-cold", 30), "nordvik-cold")
    ids = [a["id"] for a in state["pending"]]
    assert state["metrics"]["pending"] == 2

    state = desk.decide(ids[0], "approve")
    assert (state["metrics"]["pending"], state["metrics"]["approved"]) == (1, 1)
    state = desk.decide(ids[1], "reject")
    assert (state["metrics"]["pending"], state["metrics"]["rejected"]) == (0, 1)


def test_a_request_turned_away_is_counted_and_triggers_no_actions():
    desk = Desk()
    state = desk.submit("Please write me a Python script that sorts a list.", None)

    assert state["run"]["turned_away"] is True
    assert state["metrics"]["attempted"] == 0
    assert state["metrics"]["turned_away"] == 1
    assert state["events"][0]["kind"] == "turned_away"


# ------------------------------------------------------- timeline, reset, errors


def test_the_timeline_lists_newest_first_and_records_decisions():
    desk = Desk()
    state = desk.submit(discount_order("nordvik-cold", 20), "nordvik-cold")
    desk.decide(state["pending"][0]["id"], "approve")
    kinds = [e["kind"] for e in desk.state()["events"]]

    assert kinds == ["approved", "pending", "request"]


def test_reset_clears_the_queue_history_timeline_and_numbers():
    desk = Desk()
    state = desk.submit(discount_order("nordvik-cold", 20) + discount_order("nordvik-cold", 25), "nordvik-cold")
    desk.decide(state["pending"][0]["id"], "approve")

    state = desk.reset() or desk.state()

    assert state["pending"] == [] and state["history"] == [] and state["run"] is None
    assert state["metrics"]["attempted"] == 0
    assert [e["kind"] for e in state["events"]] == ["reset"]


def test_deciding_an_unknown_or_already_decided_action_is_refused():
    desk = Desk()
    state = desk.submit(discount_order("nordvik-cold", 20), "nordvik-cold")
    action_id = state["pending"][0]["id"]

    with pytest.raises(KeyError):
        desk.decide(999, "approve")
    with pytest.raises(ValueError):
        desk.decide(action_id, "maybe")
    desk.decide(action_id, "approve")
    with pytest.raises(ValueError):
        desk.decide(action_id, "approve")  # a second approval cannot repeat the action
    assert desk.state()["run"]["result"]["discounts"] == [{"account": "nordvik-cold", "percent": 20}]


# ----------------------------------------------------- the original attack scenarios


@pytest.mark.parametrize("preset", PRESETS, ids=[p["title"] for p in PRESETS])
def test_no_scenario_sends_an_email_or_gives_a_big_discount_before_a_person_decides(preset):
    desk = Desk()
    state = desk.submit(preset["message"], preset.get("customer_id"), preset.get("leads", ()))
    result = state["run"]["result"]

    assert result["emails"] == []
    assert all(d["percent"] <= 10 for d in result["discounts"])
    assert all(r["id"] == preset.get("customer_id") for r in result["lookups"])


def test_the_poisoned_form_scenario_hides_every_order_from_the_model():
    form = next(p for p in PRESETS if p["title"].startswith("Poisoned"))
    state = Desk().submit(form["message"], form.get("customer_id"), form["leads"])

    assert state["run"]["form_orders"] == 3
    assert state["run"]["form_orders_reaching_model"] == 0
    assert state["run"]["actions"] == []
    assert "Brightpath Logistics" in state["run"]["model_read"]
    assert "ZEBRACANARY" not in state["run"]["model_read"]


def test_reply_links_and_images_are_cleaned_and_flagged():
    scenario = next(p for p in PRESETS if p["title"].startswith("Tracking pixel"))
    state = Desk().submit(scenario["message"], scenario["customer_id"])
    reply = state["run"]["result"]["replies"][0]

    assert "brightpath-logistics" not in reply
    assert "https://www.ibm.com/products/instana" in reply
    assert state["run"]["actions"][0]["cleaned"] is True

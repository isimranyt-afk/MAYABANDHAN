from app.subscriptions import PAYEE_NAMES, PLANS, _norm


def test_subscription_plan_amounts_and_durations_are_configured():
    assert [(p["days"], p["amount"]) for p in PLANS] == [
        (30, 99), (60, 179), (90, 249), (180, 399), (365, 499)
    ]


def test_payee_name_matching_is_case_and_spacing_insensitive():
    accepted = {_norm(name) for name in PAYEE_NAMES}
    assert _norm("MayaBandhan") in accepted
    assert _norm("IMRAN SHOP") in accepted
    assert _norm("imran sekh") in accepted
    assert _norm("IMRAN WRONG") not in accepted

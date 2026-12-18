from netcheck.acl import evaluate, round_trip
from netcheck.cidr import overlaps


def test_overlaps_found_between_spoke_and_onprem():
    r = {"spoke-a": "10.1.0.0/16", "spoke-b": "10.2.0.0/16", "onprem": "10.1.128.0/17"}
    assert overlaps(r) == [("onprem", "spoke-a")]
    assert overlaps({"a": "10.0.0.0/16", "b": "10.1.0.0/16"}) == []


IN = [{"number": 100, "proto": "tcp", "from": 443, "to": 443, "cidr": "0.0.0.0/0", "action": "allow"}]


def test_missing_return_path_is_a_silent_drop():
    out_missing = [{"number": 100, "proto": "tcp", "from": 443, "to": 443, "cidr": "0.0.0.0/0", "action": "allow"}]
    assert not round_trip(IN, out_missing, "10.9.0.5", 443)["ok"]
    out_ok = [{"number": 100, "proto": "tcp", "from": 1024, "to": 65535, "cidr": "0.0.0.0/0", "action": "allow"}]
    assert round_trip(IN, out_ok, "10.9.0.5", 443)["ok"]


def test_rule_order_lowest_number_wins():
    rules = [{"number": 200, "proto": "all", "from": 0, "to": 65535, "cidr": "0.0.0.0/0", "action": "allow"},
             {"number": 100, "proto": "all", "from": 0, "to": 65535, "cidr": "10.0.0.0/8", "action": "deny"}]
    assert evaluate(rules, "tcp", 22, "10.1.1.1") == "deny"
    assert evaluate(rules, "tcp", 22, "8.8.8.8") == "allow"
    assert evaluate([], "tcp", 22, "8.8.8.8") == "deny"

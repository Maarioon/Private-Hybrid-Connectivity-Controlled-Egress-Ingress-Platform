"""NACL evaluation (stateless, ordered rules) and the return-path check."""
from __future__ import annotations

import ipaddress


def _match(rule, proto, port, ip):
    return (rule["proto"] in ("all", proto) and rule["from"] <= port <= rule["to"]
            and ipaddress.ip_address(ip) in ipaddress.ip_network(rule["cidr"]))


def evaluate(rules: list[dict], proto: str, port: int, ip: str) -> str:
    for r in sorted(rules, key=lambda r: r["number"]):          # lowest rule number wins
        if _match(r, proto, port, ip):
            return r["action"]
    return "deny"                                                 # implicit final deny


def round_trip(inbound: list[dict], outbound: list[dict], client_ip: str, server_port: int,
               client_ephemeral: int = 49152) -> dict:
    """NACLs are stateless: request needs inbound allow on the server port AND the reply needs an
    outbound allow towards the client's ephemeral port."""
    req = evaluate(inbound, "tcp", server_port, client_ip)
    rep = evaluate(outbound, "tcp", client_ephemeral, client_ip)
    return {"request": req, "reply": rep, "ok": req == "allow" and rep == "allow"}

"""CIDR conflict detection."""
from __future__ import annotations

import ipaddress
from itertools import combinations


def overlaps(ranges: dict[str, str]) -> list[tuple[str, str]]:
    nets = {k: ipaddress.ip_network(v) for k, v in ranges.items()}
    return sorted((a, b) for a, b in combinations(sorted(nets), 2) if nets[a].overlaps(nets[b]))

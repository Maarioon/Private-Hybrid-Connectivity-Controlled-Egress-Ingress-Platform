# Private Hybrid Connectivity & Controlled Egress/Ingress Platform

Hub-and-spoke private networking with Transit Gateway, PrivateLink endpoints and a connectivity analyzer that finds overlaps, asymmetric routes and silent drops before they bite.

![Architecture](docs/architecture.svg)

## Problem

Banks and security-conscious enterprises forbid public exposure and tightly control outbound traffic. Problems show up as overlapping CIDRs, DNS that fails across the hybrid boundary, and silently dropped packets from over-tight security groups or NACLs.

## Architecture

- Spoke VPCs with no public IPs attach to a Transit Gateway; on-premises connects through Site-to-Site VPN or Direct Connect.
- AWS APIs are reached via interface endpoints (PrivateLink) and private DNS; outbound internet goes through a central inspection VPC.
- `netcheck` validates a design offline: CIDR overlaps between spokes and on-prem, NACL ephemeral return ports, and security-group reachability.

| Component | Role |
|---|---|
| `netcheck/cidr.py` | Overlap detection across spokes and on-prem ranges |
| `netcheck/acl.py` | NACL/security group rule evaluation including ephemeral return ports |
| `terraform/` | Transit Gateway, two spoke VPCs and attachments, interface endpoint, private hosted zone |

## Operational challenges and how this design handles them

| Challenge | Approach |
|---|---|
| Overlapping CIDRs | Checked before attachment; report lists every conflicting pair |
| Silent drops | NACLs are stateless: the checker requires an allow for the return path (ephemeral ports 1024-65535) |
| Hybrid DNS | Private hosted zone associated with spokes; resolver endpoints documented in `docs/dns.md` |

## Getting started

```bash
pip install -r requirements-dev.txt && python -m pytest
cd terraform && terraform init -backend=false && terraform validate
```

## How to prove it works

- `pytest` covers overlaps, stateless NACL return traffic and rule ordering.
- `terraform validate`.

## Layout

```
src dirs   netcheck
terraform/  infrastructure
other       docs
tests/      unit tests
```

## License

MIT

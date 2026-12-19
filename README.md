# Private Hybrid Connectivity & Controlled Egress/Ingress Platform

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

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

Full detail, with Windows and macOS/Linux commands, expected output and troubleshooting, is in the [step-by-step guide](docs/STEP-BY-STEP.md). The short version:

1. Install Git and Python 3.11+ (add Docker Desktop and Terraform if the guide's prerequisites list them).
2. Clone and enter the repo: `git clone https://github.com/Maarioon/Private-Hybrid-Connectivity-Controlled-Egress-Ingress-Platform.git` then `cd` into it.
3. Create and activate a virtual environment: `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1` (Windows) or `source .venv/bin/activate` (macOS/Linux).
4. Install and test:

```bash
pip install -r requirements-dev.txt && python -m pytest
cd terraform && terraform init -backend=false && terraform validate
```

5. Continue with *Build and understand it, step by step* in the guide to run the stack, deploy and adapt it.

## How to prove it works

- `pytest` covers overlaps, stateless NACL return traffic and rule ordering.
- `terraform validate`.

## Layout

Every tracked file and what it is for (the step-by-step guide explains each one in depth):

| Path | What it is |
|---|---|
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `docs/dns.md` | Documentation |
| `netcheck/acl.py` | NACL evaluation (stateless, ordered rules) and the return-path check. |
| `netcheck/cidr.py` | CIDR conflict detection. |
| `requirements-dev.txt` | Python dependencies |
| `terraform/main.tf` | Terraform configuration (7 resources) |
| `terraform/versions.tf` | Terraform and provider version pins |
| `tests/test_core.py` | Unit tests (3 test functions) |

## License

MIT

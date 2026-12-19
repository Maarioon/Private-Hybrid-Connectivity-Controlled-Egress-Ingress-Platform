# Private Hybrid Connectivity & Controlled Egress/Ingress Platform: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Deploy the infrastructure](#deploy-the-infrastructure)
8. [Verify it works](#verify-it-works)
9. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
10. [Make it your own](#make-it-your-own)
11. [Troubleshooting](#troubleshooting)
12. [Clean up](#clean-up)
13. [Further reading](#further-reading)

## What you are building

Hub-and-spoke private networking with Transit Gateway, PrivateLink endpoints and a connectivity analyzer that finds overlaps, asymmetric routes and silent drops before they bite.

**The problem it solves.** Banks and security-conscious enterprises forbid public exposure and tightly control outbound traffic. Problems show up as overlapping CIDRs, DNS that fails across the hybrid boundary, and silently dropped packets from over-tight security groups or NACLs.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Intermediate |
| Time to reproduce | 3 to 5 hours including cloud deployment |
| What you need | Git, Python 3.11+, Terraform 1.5+, AWS CLI v2 |
| Cloud cost | Deploying the Terraform creates billable AWS resources; see [Clean up](#clean-up). Running the tests costs nothing. |

**How much has been verified.** The unit tests pass (3 tests on the last run). `terraform validate` passes for the Terraform in this repo, but it has **not** been applied to a real AWS account by the author, so read the plan carefully before you apply. Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |
| Terraform 1.6.0+ | `winget install --id Hashicorp.Terraform -e` | `brew install hashicorp/tap/terraform` | `terraform version` |
| AWS CLI v2 | `winget install --id Amazon.AWSCLI -e` | `brew install awscli` | `aws --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

**An AWS account** is also required for the deployment steps. Create one at <https://aws.amazon.com>, then create an IAM user or SSO profile for yourself (do not use the root user for daily work), and configure it:

```bash
aws configure sso        # recommended: short-lived credentials
# or: aws configure         # access key + secret for an IAM user
aws sts get-caller-identity   # prints the account you are about to change
```
Always run that last command before `terraform apply`. It prints the account ID and ARN that Terraform will act on. **Never paste that account ID into a public repository, issue or screenshot.**

## Get the code

```bash
git clone https://github.com/Maarioon/Private-Hybrid-Connectivity-Controlled-Egress-Ingress-Platform.git
cd Private-Hybrid-Connectivity-Controlled-Egress-Ingress-Platform
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.editorconfig` | Editor formatting rules |
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `LICENSE` | MIT license |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `docs/dns.md` | Documentation |
| `netcheck/__init__.py` | Package marker |
| `netcheck/acl.py` | NACL evaluation (stateless, ordered rules) and the return-path check. |
| `netcheck/cidr.py` | CIDR conflict detection. |
| `requirements-dev.txt` | Python dependencies |
| `terraform/.terraform.lock.hcl` | Pinned provider checksums (commit this file) |
| `terraform/main.tf` | Terraform configuration (7 resources) |
| `terraform/versions.tf` | Terraform and provider version pins |
| `tests/__init__.py` | Package marker |
| `tests/test_core.py` | Unit tests (3 test functions) |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -r requirements-dev.txt
```
`requirements-dev.txt` lists exactly what is needed:

```text
pytest>=8
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
What you should see: every test line ending in `PASSED`, and a final summary like:

```text
3 passed, 1 warning in 0.05s
```
## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. Spoke VPCs with no public IPs attach to a Transit Gateway; on-premises connects...

**What and why.** Spoke VPCs with no public IPs attach to a Transit Gateway; on-premises connects through Site-to-Site VPN or Direct Connect.

**Implemented in Terraform.** This step is infrastructure, so it is built by these resources (see the full variable and resource tables in [Deploy the infrastructure](#deploy-the-infrastructure)):

| Resource | Name | Purpose |
|---|---|---|
| `aws_ec2_transit_gateway` | `hub` | Transit Gateway (hub for VPC / on-prem connectivity) |
| `aws_vpc` | `spoke` | Virtual private network |
| `aws_ec2_transit_gateway_vpc_attachment` | `spoke` | Attaches a VPC to a Transit Gateway |
| `aws_vpc_endpoint` | `ssm` | Private connection to an AWS service (PrivateLink / gateway endpoint) |

To build this step yourself: copy the resource blocks into your own `.tf` file, change the names, run `terraform validate`, then `terraform plan` and read the plan before applying.

**Checkpoint 1.** Re-read the files above and confirm you can explain what each one does before moving on. If a test fails, the failure message names the exact function and the expected value.

### Step 2. AWS APIs are reached via interface endpoints (PrivateLink) and private DNS; outbound...

**What and why.** AWS APIs are reached via interface endpoints (PrivateLink) and private DNS; outbound internet goes through a central inspection VPC.

**Implemented in Terraform.** This step is infrastructure, so it is built by these resources (see the full variable and resource tables in [Deploy the infrastructure](#deploy-the-infrastructure)):

| Resource | Name | Purpose |
|---|---|---|
| `aws_vpc` | `spoke` | Virtual private network |
| `aws_vpc_endpoint` | `ssm` | Private connection to an AWS service (PrivateLink / gateway endpoint) |
| `aws_route53_zone` | `internal` | DNS zone |

To build this step yourself: copy the resource blocks into your own `.tf` file, change the names, run `terraform validate`, then `terraform plan` and read the plan before applying.

**Checkpoint 2.** Re-read the files above and confirm you can explain what each one does before moving on. If a test fails, the failure message names the exact function and the expected value.

### Step 3. netcheck validates a design offline: CIDR overlaps between spokes and on-prem, NACL...

**What and why.** `netcheck` validates a design offline: CIDR overlaps between spokes and on-prem, NACL ephemeral return ports, and security-group reachability.

**Files for this step:** `netcheck/__init__.py`, `netcheck/acl.py`, `netcheck/cidr.py`

<details>
<summary><code>netcheck/__init__.py</code> (0 lines) &mdash; click to read the full file</summary>

```python

```

</details>

`netcheck/acl.py` explained: NACL evaluation (stateless, ordered rules) and the return-path check.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `_match` | def | `(rule, proto, port, ip)` | see source |
| `evaluate` | def | `(rules: list[dict], proto: str, port: int, ip: str) -> str` | see source |
| `round_trip` | def | `(inbound: list[dict], outbound: list[dict], client_ip: str, server_port: int, client_ephemeral: int=49152) -> ` | NACLs are stateless: request needs inbound allow on the server port AND the reply needs an outbound allow towards the client's ephemeral port. |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `_match` (line 7)
  - **Takes** `rule`, `proto`, `port`, `ip`
  - **Calls** `ip_address`, `ip_network`
  - **Returns** `rule['proto'] in ('all', proto) and rule['from'] <= port <= rule['to']`
- `evaluate` (line 12)
  - **Takes** `rules` (`list[dict]`), `proto` (`str`), `port` (`int`), `ip` (`str`)
  - **Decides on** `_match(r, proto, port, ip)`
  - **Calls** `_match`
  - **Returns** `'deny'`; `r['action']`
- `round_trip` (line 19): NACLs are stateless: request needs inbound allow on the server port AND the reply needs an
  - **Takes** `inbound` (`list[dict]`), `outbound` (`list[dict]`), `client_ip` (`str`), `server_port` (`int`), `client_ephemeral` (`int`)
  - **Calls** `evaluate`
  - **Returns** `{'request': req, 'reply': rep, 'ok': req == 'allow' and rep == 'allow'`

<details>
<summary><code>netcheck/acl.py</code> (25 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

`netcheck/cidr.py` explained: CIDR conflict detection.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `overlaps` | def | `(ranges: dict[str, str]) -> list[tuple[str, str]]` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `overlaps` (line 8)
  - **Takes** `ranges` (`dict[str, str]`)
  - **Calls** `ip_network`, `combinations`, `overlaps`
  - **Returns** `sorted(((a, b) for a, b in combinations(sorted(nets), 2) if nets[a].ov`

<details>
<summary><code>netcheck/cidr.py</code> (10 lines) &mdash; click to read the full file</summary>

```python
"""CIDR conflict detection."""
from __future__ import annotations

import ipaddress
from itertools import combinations


def overlaps(ranges: dict[str, str]) -> list[tuple[str, str]]:
    nets = {k: ipaddress.ip_network(v) for k, v in ranges.items()}
    return sorted((a, b) for a, b in combinations(sorted(nets), 2) if nets[a].overlaps(nets[b]))
```

</details>

**Checkpoint 3.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

## Deploy the infrastructure

> **Read this first.** The commands below create real AWS resources in your account, and some of them cost money while they exist. `terraform plan` is free and changes nothing, so always run it and read it before `apply`. When you finish experimenting run `terraform destroy` (see [Clean up](#clean-up)).

### Terraform root: `terraform`

Files: `main.tf`, `versions.tf`. Providers: aws.

**Resources it creates and why each exists**

| Resource | Name | Purpose |
|---|---|---|
| `aws_ec2_transit_gateway` | `hub` | Transit Gateway (hub for VPC / on-prem connectivity) |
| `aws_vpc` | `spoke` | Virtual private network |
| `aws_subnet` | `spoke` | Subnet inside a VPC |
| `aws_ec2_transit_gateway_vpc_attachment` | `spoke` | Attaches a VPC to a Transit Gateway |
| `aws_security_group` | `endpoints` | Stateful firewall rules |
| `aws_vpc_endpoint` | `ssm` | Private connection to an AWS service (PrivateLink / gateway endpoint) |
| `aws_route53_zone` | `internal` | DNS zone |

**Step 1. Move into the folder and download the providers**

```bash
cd terraform
terraform init
```
`init` downloads the provider plugins and prepares the working directory. It is safe to run repeatedly.

**Step 2. Format and validate** (catches typos and wrong argument names without touching AWS)

```bash
terraform fmt -check
terraform validate
```
You should see `Success! The configuration is valid.`

**Step 3. (Optional) override variables.** Create `terraform.tfvars` next to the `.tf` files. It is git-ignored, so values stay private:

```hcl
# no variables to set
```
**Step 4. Preview the changes**

```bash
terraform plan -out tfplan
```
Read the list. `+` means create, `~` update in place, `-` destroy. On a first run you should see only `+` lines. If you see anything you do not understand, stop and ask before continuing.

**Step 5. Apply exactly the plan you reviewed**

```bash
terraform apply tfplan
```
**Step 6. Confirm the result**

```bash
terraform output
terraform state list
```
<details>
<summary><code>terraform/main.tf</code> (63 lines) &mdash; click to read the full file</summary>

```hcl
provider "aws" {
  region = "us-east-1"
}

locals {
  spokes = {
    a = "10.1.0.0/16"
    b = "10.2.0.0/16"
  }
}

resource "aws_ec2_transit_gateway" "hub" {
  description = "hub"
}

resource "aws_vpc" "spoke" {
  for_each             = local.spokes
  cidr_block           = each.value
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "spoke-${each.key}" }
}

resource "aws_subnet" "spoke" {
  for_each   = local.spokes
  vpc_id     = aws_vpc.spoke[each.key].id
  cidr_block = cidrsubnet(each.value, 8, 1)
}

resource "aws_ec2_transit_gateway_vpc_attachment" "spoke" {
  for_each           = local.spokes
  transit_gateway_id = aws_ec2_transit_gateway.hub.id
  vpc_id             = aws_vpc.spoke[each.key].id
  subnet_ids         = [aws_subnet.spoke[each.key].id]
}

resource "aws_security_group" "endpoints" {
  name   = "endpoints"
  vpc_id = aws_vpc.spoke["a"].id
  ingress {
    description = "HTTPS from the spoke"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [local.spokes["a"]]
  }
}

resource "aws_vpc_endpoint" "ssm" {
  vpc_id              = aws_vpc.spoke["a"].id
  service_name        = "com.amazonaws.us-east-1.ssm"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [aws_subnet.spoke["a"].id]
  security_group_ids  = [aws_security_group.endpoints.id]
  private_dns_enabled = true
}

resource "aws_route53_zone" "internal" {
  name = "corp.internal"
  vpc {
    vpc_id = aws_vpc.spoke["a"].id
  }
}
```

</details>

<details>
<summary><code>terraform/versions.tf</code> (9 lines) &mdash; click to read the full file</summary>

```hcl
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}
```

</details>

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_core.py` | `test_overlaps_found_between_spoke_and_onprem` | Overlaps found between spoke and onprem. |
| `tests/test_core.py` | `test_missing_return_path_is_a_silent_drop` | Missing return path is a silent drop. |
| `tests/test_core.py` | `test_rule_order_lowest_number_wins` | Rule order lowest number wins. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

**Further checks suggested by the project:**

- `pytest` covers overlaps, stateless NACL return traffic and rule ordering.
- `terraform validate`.

## How the CI pipeline protects you

`.github/workflows/ci.yml` runs automatically on every push and pull request on GitHub, so nobody can merge code that breaks the checks. Its steps, in order:


Open the **Actions** tab of your fork to watch it run. A red cross means a step failed; click it to read the log, fix the cause locally with the same command, and push again.

<details>
<summary><code>.github/workflows/ci.yml</code> (28 lines) &mdash; click to read the full file</summary>

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: python -m pytest -q

  terraform:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: 1.9.8 }
      - run: terraform -chdir=terraform fmt -check -recursive
      - run: terraform -chdir=terraform init -backend=false -input=false
      - run: terraform -chdir=terraform validate
```

</details>

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Set your own values.** Put your region, domain names and sizing in `terraform.tfvars`; nothing account-specific is committed. Never commit state files or credentials.
4. **Change one resource at a time.** Edit a `.tf` file, run `terraform plan`, read the diff, apply, and commit. Small steps are easy to roll back.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

### Design decisions you should understand before changing anything

| Challenge | Approach |
|---|---|
| Overlapping CIDRs | Checked before attachment; report lists every conflicting pair |
| Silent drops | NACLs are stateless: the checker requires an allow for the return path (ephemeral ports 1024-65535) |
| Hybrid DNS | Private hosted zone associated with spokes; resolver endpoints documented in `docs/dns.md` |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |
| `Error: No valid credential sources found` | AWS credentials missing or expired | `aws sso login` or `aws configure`, then `aws sts get-caller-identity` |
| `AccessDenied` during apply | The IAM identity lacks permission | Attach the permissions the failing service needs; the message names the action |
| `BucketAlreadyExists` / name taken | S3 and some other names are global | Add a unique suffix variable to the name |
| `Error acquiring the state lock` | A previous run was interrupted | Confirm nobody else is running, then `terraform force-unlock <ID>` |
| Plan wants to destroy something unexpectedly | Resource renamed or moved | Use `terraform state mv` or a `moved` block instead of recreating |
| Provider download fails (`PROTOCOL_ERROR`, timeout) | Flaky network | Re-run `terraform init`; set `TF_PLUGIN_CACHE_DIR` to cache providers |

## Clean up

Destroy cloud resources as soon as you finish so they stop costing money:

```bash
terraform destroy
```
Review the list, type `yes`, and wait. Afterwards check the AWS console (or `terraform state list`, which should be empty). Some resources such as KMS keys are scheduled for deletion after a waiting period; that is normal.

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [Terraform AWS provider docs](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)
- [pytest documentation](https://docs.pytest.org/)
- [AWS documentation](https://docs.aws.amazon.com/)
- [GitHub Actions documentation](https://docs.github.com/actions)

- Architecture write-up for this repo: [architecture.md](architecture.md)


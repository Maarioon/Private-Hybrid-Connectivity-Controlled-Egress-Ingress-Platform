# Hands-on walkthrough: private network design, and debugging the two bugs everyone hits

Connecting VPCs to each other and to an office network goes wrong in two classic ways: **overlapping IP ranges** (two networks both use `10.1.x.x` and can never be joined) and **stateless network ACLs that block the reply** (the request is allowed in, the response is silently dropped). This project turns both into tested checkers (`netcheck/cidr.py`, `netcheck/acl.py`) and builds the hub-and-spoke foundation with Transit Gateway, private endpoints and internal DNS.

Time: about 75 minutes. Python 3.11+ locally. Terraform 1.6+ and a lab AWS account for the cloud part.

---

## Step 1. Tests

```powershell
git clone https://github.com/Maarioon/Private-Hybrid-Connectivity-Controlled-Egress-Ingress-Platform.git
cd Private-Hybrid-Connectivity-Controlled-Egress-Ingress-Platform
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

## Step 2. Find overlapping ranges before you connect anything (`netcheck/cidr.py`)

`overlaps({name: cidr, ...})` returns every pair of names whose ranges overlap. Real run with an on-premises network, two spokes and a VPN range:

```python
overlaps({"onprem": "10.0.0.0/16", "a": "10.1.0.0/16",
          "b": "10.1.5.0/24", "vpn": "10.0.128.0/17"})
# [('a', 'b'), ('onprem', 'vpn')]
```

`b` sits inside `a`, and `vpn` sits inside `onprem`. Neither pair could ever be routed to each other: an address like `10.1.5.7` would be ambiguous. Run this check in CI over a file that lists **every** network the company owns, including on-premises and acquisitions, before any VPC is created. Renumbering a live VPC later is painful.

## Step 3. Reason about NACLs (`netcheck/acl.py`)

**Security groups are stateful** (replies are allowed automatically). **Network ACLs are stateless**: they are a numbered list of rules applied to every packet in each direction, so you need rules for the request **and** the reply. Evaluation: lowest rule number that matches wins; no match is an implicit deny.

`evaluate(rules, proto, port, ip)` returns `allow` or `deny`; `round_trip(inbound, outbound, client_ip, server_port)` checks both directions, with the reply going to the client's **ephemeral port** (default 49152; clients use ports in 1024 to 65535).

Real runs with inbound rules `50: deny 10.9.0.0/16 on 443` and `100: allow 10.0.0.0/8 on 443`, outbound `100: allow 10.0.0.0/8 ports 1024-65535`:

```text
evaluate 443 from 10.1.2.3   -> allow     (matches rule 100)
evaluate 443 from 10.9.1.1   -> deny      (rule 50 matches first, even though rule 100 would allow)
evaluate 22  from 10.1.2.3   -> deny      (implicit final deny)
round_trip, normal client     -> {'request': 'allow', 'reply': 'allow', 'ok': True}
round_trip, NO outbound rules -> {'request': 'allow', 'reply': 'deny',  'ok': False}   <- the classic bug
round_trip, from 10.9.1.1     -> {'request': 'deny',  'reply': 'allow', 'ok': False}
```

The second case is the one that costs hours: connections hang (no error, no refusal) because the SYN-ACK is dropped on the way out. This checker makes it a thirty-second diagnosis. Remember to put the specific rule (the deny) at a **lower number** than the broad allow.

## Step 4. The infrastructure (`terraform/main.tf`)

| Resource | Purpose |
|---|---|
| `aws_ec2_transit_gateway.hub` | The hub: one router connecting all spokes |
| `aws_vpc.spoke` for `a` (`10.1.0.0/16`) and `b` (`10.2.0.0/16`) | Two spokes with DNS support and hostnames; distinct ranges, so no overlap |
| `aws_subnet.spoke` | A `/24` carved from each spoke range with `cidrsubnet(range, 8, 1)` |
| `aws_ec2_transit_gateway_vpc_attachment.spoke` | Attaches each spoke to the hub |
| `aws_security_group.endpoints` | Allows HTTPS (443) only from spoke A's own range |
| `aws_vpc_endpoint.ssm` | An **interface endpoint** for Systems Manager with private DNS: instances use SSM without any internet route |
| `aws_route53_zone.internal` | Private hosted zone `corp.internal` associated with spoke A |

What is missing for a working end-to-end network (do these as exercises): route table entries in each spoke pointing the other spoke's CIDR at the Transit Gateway (attachment alone does not route), a VPN or Direct Connect attachment to on-premises, `ssmmessages` and `ec2messages` endpoints (Session Manager needs all three), and egress controls (a NAT gateway or inspection VPC with a firewall for "controlled egress").

```powershell
aws sso login
cd terraform
terraform init
terraform validate
terraform plan -out tfplan
```

## Step 5. Verify connectivity

After adding routes and launching a test instance in each spoke:

```powershell
aws ec2 describe-transit-gateway-attachments --query "TransitGatewayAttachments[].[TransitGatewayAttachmentId,State]"
aws ec2 create-network-insights-path --source <eni-a> --destination <eni-b> --protocol tcp --destination-port 443
```

**VPC Reachability Analyzer** tells you exactly which route table, security group or NACL blocks a path, the cloud-native version of `round_trip`.

## Exercises

1. Add TGW route table entries (`aws_route`) so spoke A reaches spoke B.
2. Add the two other endpoints Session Manager needs.
3. Add a third spoke `c = 10.1.128.0/17` and let `overlaps` catch the mistake before apply (use a `terraform_data` precondition or a CI step).
4. Extend `evaluate` to handle `deny` rules with port ranges and test rule ordering.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Connection hangs, no refusal | NACL blocks the reply | `round_trip` shows `reply: deny`; add the outbound ephemeral rule |
| Spokes cannot reach each other | No routes to the TGW | Add routes for the other spoke's CIDR |
| SSM Session Manager will not connect | Only one of three endpoints exists | Add `ssmmessages` and `ec2messages` |
| Attachment creation fails | Overlapping or invalid subnet | Run `overlaps`; one subnet per AZ is enough |

## Clean up

`terraform destroy` (Transit Gateway attachments bill hourly).

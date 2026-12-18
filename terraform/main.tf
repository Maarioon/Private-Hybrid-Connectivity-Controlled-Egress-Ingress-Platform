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

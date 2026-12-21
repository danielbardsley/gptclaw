# Two fault domains. Database subnets have only the implicit local route.
data "aws_availability_zones" "available" {
  count = local.network
  state = "available"
  filter {
    name   = "zone-type"
    values = ["availability-zone"]
  }
}

locals {
  zones = local.static ? {} : { for i in range(2) : tostring(i) => data.aws_availability_zones.available[0].names[i] }
  tiers = local.static ? {} : { for item in setproduct(["public", "tasks", "database"], ["0", "1"]) : join("-", item) => {
    tier = item[0], zone = item[1], net = index(["public", "tasks", "database"], item[0]) * 2 + tonumber(item[1])
  } if item[0] != "database" || var.release.database }
  task_subnets = [for i in keys(local.zones) : aws_subnet.tier["tasks-${i}"].id]
}

resource "aws_vpc" "product" {
  count                = local.network
  cidr_block           = local.r.cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = { Name = local.name }
}
resource "aws_internet_gateway" "public" {
  count  = local.network
  vpc_id = aws_vpc.product[0].id
}
resource "aws_subnet" "tier" {
  for_each                = local.tiers
  vpc_id                  = aws_vpc.product[0].id
  availability_zone       = local.zones[each.value.zone]
  cidr_block              = cidrsubnet(local.r.cidr, 3, each.value.net)
  map_public_ip_on_launch = false
  tags                    = { Name = "${local.name}-${each.key}" }
}
resource "aws_eip" "egress" {
  for_each = local.zones
  domain   = "vpc"
}
resource "aws_nat_gateway" "egress" {
  for_each      = local.zones
  allocation_id = aws_eip.egress[each.key].id
  subnet_id     = aws_subnet.tier["public-${each.key}"].id
  depends_on    = [aws_internet_gateway.public]
}
resource "aws_route_table" "tier" {
  for_each = local.tiers
  vpc_id   = aws_vpc.product[0].id
}
resource "aws_route" "default" {
  for_each               = { for k, v in local.tiers : k => v if v.tier != "database" }
  route_table_id         = aws_route_table.tier[each.key].id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = each.value.tier == "public" ? aws_internet_gateway.public[0].id : null
  nat_gateway_id         = each.value.tier == "tasks" ? aws_nat_gateway.egress[each.value.zone].id : null
}
resource "aws_route_table_association" "tier" {
  for_each       = local.tiers
  route_table_id = aws_route_table.tier[each.key].id
  subnet_id      = aws_subnet.tier[each.key].id
}

resource "aws_security_group" "tier" {
  for_each = toset(local.static ? [] : concat(["entry", "tasks"], var.release.database ? ["database"] : []))
  name     = "${local.name}-${each.key}"
  vpc_id   = aws_vpc.product[0].id
}
data "aws_ec2_managed_prefix_list" "cloudfront" {
  count = local.edge ? 1 : 0
  name  = "com.amazonaws.global.cloudfront.origin-facing"
}
resource "aws_vpc_security_group_ingress_rule" "https" {
  count             = local.network
  security_group_id = aws_security_group.tier["entry"].id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = local.edge ? null : "0.0.0.0/0"
  prefix_list_id    = local.edge ? data.aws_ec2_managed_prefix_list.cloudfront[0].id : null
}
resource "aws_vpc_security_group_egress_rule" "application" {
  count                        = local.network
  security_group_id            = aws_security_group.tier["entry"].id
  referenced_security_group_id = aws_security_group.tier["tasks"].id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
}
resource "aws_vpc_security_group_ingress_rule" "application" {
  count                        = local.network
  security_group_id            = aws_security_group.tier["tasks"].id
  referenced_security_group_id = aws_security_group.tier["entry"].id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
}
resource "aws_vpc_security_group_egress_rule" "service_apis" {
  count             = local.network
  security_group_id = aws_security_group.tier["tasks"].id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}
resource "aws_vpc_security_group_egress_rule" "postgres" {
  count                        = local.db
  security_group_id            = aws_security_group.tier["tasks"].id
  referenced_security_group_id = aws_security_group.tier["database"].id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}
resource "aws_vpc_security_group_ingress_rule" "postgres" {
  count                        = local.db
  security_group_id            = aws_security_group.tier["database"].id
  referenced_security_group_id = aws_security_group.tier["tasks"].id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

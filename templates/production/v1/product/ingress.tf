locals {
  viewer_region = local.cdn ? "us-east-1" : local.r.region
  cert_regions  = toset(concat([local.viewer_region], local.static ? [] : [local.r.region]))
  # ACM uses the same validation token for the same account and name across regions.
  challenge = one(aws_acm_certificate.site[local.viewer_region].domain_validation_options)
}

resource "aws_acm_certificate" "site" {
  for_each          = local.cert_regions
  region            = each.key
  domain_name       = local.hostname
  validation_method = "DNS"
  lifecycle {
    create_before_destroy = true
  }
}
resource "aws_route53_record" "challenge" {
  zone_id = local.r.zone_id
  name    = local.challenge.resource_record_name
  type    = local.challenge.resource_record_type
  records = [local.challenge.resource_record_value]
  ttl     = 300
}
resource "aws_acm_certificate_validation" "site" {
  for_each                = local.cert_regions
  region                  = each.key
  certificate_arn         = aws_acm_certificate.site[each.key].arn
  validation_record_fqdns = [aws_route53_record.challenge.fqdn]
}

resource "aws_route53_record" "public" {
  count   = var.release.traffic == "closed" ? 0 : 1
  zone_id = local.r.zone_id
  name    = local.hostname
  type    = "A"
  alias {
    name                   = local.cdn ? aws_cloudfront_distribution.site[0].domain_name : aws_lb.app[0].dns_name
    zone_id                = local.cdn ? aws_cloudfront_distribution.site[0].hosted_zone_id : aws_lb.app[0].zone_id
    evaluate_target_health = false
  }
  depends_on = [aws_wafv2_web_acl_association.regional, aws_lb_listener_rule.live]
}

resource "aws_lb" "app" {
  count                      = local.network
  name                       = local.short
  load_balancer_type         = "application"
  internal                   = local.edge
  security_groups            = [aws_security_group.tier["entry"].id]
  subnets                    = local.edge ? local.task_subnets : [for i in keys(local.zones) : aws_subnet.tier["public-${i}"].id]
  drop_invalid_header_fields = true
  desync_mitigation_mode     = "strictest"
  enable_http2               = true
  depends_on                 = [aws_internet_gateway.public, aws_route_table_association.tier]
}
resource "aws_lb_target_group" "app" {
  for_each             = local.slots
  name                 = "${local.short}-${substr(each.key, 0, 1)}"
  target_type          = "ip"
  vpc_id               = aws_vpc.product[0].id
  port                 = 8080
  protocol             = "HTTP"
  deregistration_delay = 60
  health_check {
    path                = "/ready"
    healthy_threshold   = 2
    unhealthy_threshold = 3
    interval            = 15
    timeout             = 5
    matcher             = "200"
  }
}
resource "aws_lb_listener" "https" {
  count             = local.network
  load_balancer_arn = aws_lb.app[0].arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = aws_acm_certificate_validation.site[local.r.region].certificate_arn
  default_action {
    type = "fixed-response"
    fixed_response {
      content_type = "text/plain"
      message_body = "Unavailable"
      status_code  = "403"
    }
  }
}

# Associate even an inactive target group with the ALB before ECS registers tasks.
# WAF limits the operator probe header to the declared tester on both paths.
resource "aws_lb_listener_rule" "probe" {
  for_each     = local.slots
  listener_arn = aws_lb_listener.https[0].arn
  priority     = each.key == "blue" ? 1 : 2
  condition {
    host_header {
      values = [local.hostname]
    }
  }
  condition {
    path_pattern {
      values = ["/ready", "/health"]
    }
  }
  condition {
    http_header {
      http_header_name = "X-Release-Slot"
      values           = [each.key]
    }
  }
  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app[each.key].arn
  }
  depends_on = [aws_wafv2_web_acl_association.regional]
}
resource "aws_lb_listener_rule" "live" {
  for_each = local.static || var.release.traffic == "closed" ? {} : {
    web    = { priority = 10, paths = ["/", "/requests/*"] }
    assets = { priority = 12, paths = ["/app.js", "/app.css"] }
    api    = { priority = 11, paths = ["/api/v1/session", "/api/v1/requests", "/api/v1/requests/*"] }
  }
  listener_arn = aws_lb_listener.https[0].arn
  priority     = each.value.priority
  condition {
    host_header {
      values = [local.hostname]
    }
  }
  condition {
    path_pattern {
      values = each.value.paths
    }
  }
  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app[var.release.active].arn
  }
  depends_on = [aws_ecs_service.app]
}

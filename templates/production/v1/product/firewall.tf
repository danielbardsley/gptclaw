locals {
  scope = local.cdn ? "CLOUDFRONT" : "REGIONAL"
}
resource "aws_wafv2_ip_set" "tester" {
  region             = local.viewer_region
  name               = "${local.name}-tester"
  scope              = local.scope
  ip_address_version = "IPV4"
  addresses          = var.release.traffic == "closed" || var.release.probe_ip == null ? [] : ["${var.release.probe_ip}/32"]
}
resource "aws_wafv2_web_acl" "site" {
  region = local.viewer_region
  scope  = local.scope
  name   = local.name
  default_action {
    dynamic "allow" {
      for_each = var.release.traffic == "public" ? [1] : []
      content {}
    }
    dynamic "block" {
      for_each = var.release.traffic == "public" ? [] : [1]
      content {}
    }
  }
  rule {
    name     = "reject-other-hosts"
    priority = 1
    action {
      block {}
    }
    statement {
      not_statement {
        statement {
          byte_match_statement {
            field_to_match {
              single_header {
                name = "host"
              }
            }
            positional_constraint = "EXACTLY"
            search_string         = local.hostname
            text_transformation {
              priority = 0
              type     = "LOWERCASE"
            }
          }
        }
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name}-host"
      sampled_requests_enabled   = false
    }
  }
  rule {
    name     = "limit"
    priority = 2
    action {
      block {}
    }
    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = var.release.rate_limit
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name}-limit"
      sampled_requests_enabled   = false
    }
  }
  rule {
    name     = "allow-tester"
    priority = 3
    action {
      allow {}
    }
    statement {
      ip_set_reference_statement {
        arn = aws_wafv2_ip_set.tester.arn
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name}-tester"
      sampled_requests_enabled   = false
    }
  }
  rule {
    name     = "block-probe"
    priority = 4
    action {
      block {}
    }
    statement {
      size_constraint_statement {
        comparison_operator = "GT"
        size                = 0
        field_to_match {
          single_header {
            name = "x-release-slot"
          }
        }
        text_transformation {
          priority = 0
          type     = "NONE"
        }
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name}-probe"
      sampled_requests_enabled   = false
    }
  }
  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = local.name
    sampled_requests_enabled   = false
  }
}
resource "aws_wafv2_web_acl_association" "regional" {
  count        = local.cdn ? 0 : 1
  resource_arn = aws_lb.app[0].arn
  web_acl_arn  = aws_wafv2_web_acl.site.arn
}

locals {
  bundle = sha256(jsonencode(var.release.static_files))
  bucket = "${local.short}-${local.r.account_id}-site"
}

resource "aws_s3_bucket" "site" {
  count         = local.static ? 1 : 0
  bucket        = local.bucket
  force_destroy = false
}
resource "aws_s3_bucket_public_access_block" "site" {
  count                   = local.static ? 1 : 0
  bucket                  = aws_s3_bucket.site[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "site" {
  count  = local.static ? 1 : 0
  bucket = aws_s3_bucket.site[0].id
  versioning_configuration {
    status = "Enabled"
  }
}
resource "aws_s3_object" "site" {
  for_each               = var.release.static_files
  bucket                 = aws_s3_bucket.site[0].id
  key                    = "${local.bundle}/${each.key}"
  source                 = "${path.module}/public/${each.key}"
  source_hash            = each.value.sha256
  content_type           = each.value.content_type
  server_side_encryption = "AES256"
  cache_control          = "max-age=0, must-revalidate"
  depends_on             = [aws_s3_bucket_versioning.site, aws_s3_bucket_public_access_block.site]
  lifecycle {
    create_before_destroy = true
    precondition {
      condition     = try(filesha256("${path.module}/public/${each.key}") == each.value.sha256, false)
      error_message = "Static content must match the approved digest and packaged file."
    }
  }
}
resource "aws_s3_bucket_policy" "site" {
  count  = local.static ? 1 : 0
  bucket = aws_s3_bucket.site[0].id
  policy = jsonencode({
    Version = "2012-10-17", Statement = [{
      Effect    = "Allow", Principal = { Service = "cloudfront.amazonaws.com" }, Action = "s3:GetObject", Resource = "${aws_s3_bucket.site[0].arn}/*",
      Condition = { StringEquals = { "AWS:SourceArn" = aws_cloudfront_distribution.site[0].arn } }
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.site]
}

resource "aws_cloudfront_vpc_origin" "app" {
  count = local.edge ? 1 : 0
  vpc_origin_endpoint_config {
    name                   = local.name
    arn                    = aws_lb.app[0].arn
    http_port              = 80
    https_port             = 443
    origin_protocol_policy = "https-only"
    origin_ssl_protocols {
      items    = ["TLSv1.2"]
      quantity = 1
    }
  }
  depends_on = [aws_lb_listener.https, aws_vpc_security_group_ingress_rule.https]
}

resource "aws_cloudfront_distribution" "site" {
  count               = local.cdn ? 1 : 0
  enabled             = true
  aliases             = [local.hostname]
  default_root_object = local.static ? "index.html" : null
  web_acl_id          = aws_wafv2_web_acl.site.arn
  comment             = local.name
  origin {
    origin_id                = local.name
    domain_name              = local.static ? aws_s3_bucket.site[0].bucket_regional_domain_name : aws_lb.app[0].dns_name
    origin_path              = local.static ? "/${local.bundle}" : null
    origin_access_control_id = local.static ? local.r.origin_access_control_id : null
    dynamic "vpc_origin_config" {
      for_each = local.edge ? [1] : []
      content {
        vpc_origin_id = aws_cloudfront_vpc_origin.app[0].id
      }
    }
  }
  default_cache_behavior {
    target_origin_id       = local.name
    viewer_protocol_policy = "https-only"
    allowed_methods        = local.static ? ["GET", "HEAD"] : ["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"]
    cached_methods         = ["GET", "HEAD"]
    # AWS managed CachingDisabled and (for ALB only) AllViewer.
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    origin_request_policy_id = local.edge ? "216adef6-5c7f-47e4-b989-5492eafa07d3" : null
  }
  dynamic "custom_error_response" {
    for_each = toset(["400", "403", "404", "405", "414", "416", "500", "501", "502", "503", "504"])
    content {
      error_code            = tonumber(custom_error_response.key)
      error_caching_min_ttl = 0
    }
  }
  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }
  viewer_certificate {
    acm_certificate_arn      = aws_acm_certificate_validation.site["us-east-1"].certificate_arn
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"
  }
  depends_on = [aws_s3_object.site]
}

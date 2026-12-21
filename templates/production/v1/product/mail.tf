locals {
  # https://docs.aws.amazon.com/general/latest/gr/ses.html#ses_dkim_endpoints
  regional_dkim = contains([
    "af-south-1", "ap-south-2", "ap-southeast-3", "ap-southeast-4", "ap-southeast-5",
    "ap-southeast-6", "ap-southeast-7", "ap-northeast-3", "ap-east-2", "ca-west-1",
    "eu-south-1", "eu-south-2", "eu-central-2", "il-central-1", "mx-central-1", "me-central-1"
  ], local.r.region)
  dkim_domain   = local.regional_dkim ? "dkim.${local.r.region}.amazonses.com" : "dkim.amazonses.com"
  sender_domain = "notify.${local.r.zone_name}"
  sender        = "no-reply@${local.sender_domain}"
  envelope      = "bounce.${local.sender_domain}"
}

# The v2 API permits IAM authorization against the enrolled identity ARN.
resource "aws_sesv2_email_identity" "sender" {
  count          = local.mail
  email_identity = local.sender_domain
  dkim_signing_attributes {
    next_signing_key_length = "RSA_2048_BIT"
  }
  configuration_set_name = aws_sesv2_configuration_set.mail[0].configuration_set_name
}
locals {
  dkim_tokens = var.release.email_enabled ? sort(tolist(one(aws_sesv2_email_identity.sender[0].dkim_signing_attributes).tokens)) : []
}
resource "aws_route53_record" "dkim" {
  count   = local.mail * 3
  zone_id = local.r.zone_id
  name    = "${local.dkim_tokens[count.index]}._domainkey.${local.sender_domain}"
  type    = "CNAME"
  ttl     = 300
  records = ["${local.dkim_tokens[count.index]}.${local.dkim_domain}"]
}
resource "aws_route53_record" "dmarc" {
  count   = local.mail
  zone_id = local.r.zone_id
  name    = "_dmarc.${local.sender_domain}"
  type    = "TXT"
  ttl     = 300
  records = ["v=DMARC1; p=reject; adkim=s; aspf=r"]
}
resource "aws_route53_record" "envelope" {
  count   = local.mail
  zone_id = local.r.zone_id
  name    = local.envelope
  type    = "MX"
  ttl     = 300
  records = ["10 feedback-smtp.${local.r.region}.amazonses.com"]
}
resource "aws_route53_record" "spf" {
  count   = local.mail
  zone_id = local.r.zone_id
  name    = local.envelope
  type    = "TXT"
  ttl     = 300
  records = ["v=spf1 include:amazonses.com -all"]
}
resource "aws_sesv2_email_identity_mail_from_attributes" "sender" {
  count                  = local.mail
  email_identity         = aws_sesv2_email_identity.sender[0].email_identity
  mail_from_domain       = local.envelope
  behavior_on_mx_failure = "REJECT_MESSAGE"
  depends_on             = [aws_route53_record.envelope, aws_route53_record.spf, aws_route53_record.dkim]
}

resource "aws_sesv2_configuration_set" "mail" {
  count                  = local.mail
  configuration_set_name = local.name
  sending_options {
    sending_enabled = var.release.mail != "off"
  }
  reputation_options {
    reputation_metrics_enabled = true
  }
  suppression_options {
    suppressed_reasons = ["BOUNCE", "COMPLAINT"]
  }
}

resource "aws_sns_topic" "feedback" {
  count = local.mail
  name  = "${local.name}-feedback"
}
resource "aws_sns_topic_policy" "feedback" {
  count = local.mail
  arn   = aws_sns_topic.feedback[0].arn
  policy = jsonencode({
    Version = "2012-10-17", Statement = [{
      Effect    = "Allow", Principal = { Service = "ses.amazonaws.com" }, Action = "sns:Publish", Resource = aws_sns_topic.feedback[0].arn,
      Condition = { StringEquals = { "AWS:SourceAccount" = local.r.account_id, "AWS:SourceArn" = aws_sesv2_configuration_set.mail[0].arn } }
    }]
  })
}
resource "aws_sesv2_configuration_set_event_destination" "feedback" {
  count                  = local.mail
  configuration_set_name = aws_sesv2_configuration_set.mail[0].configuration_set_name
  event_destination_name = "feedback"
  event_destination {
    enabled              = true
    matching_event_types = ["BOUNCE", "COMPLAINT"]
    sns_destination {
      topic_arn = aws_sns_topic.feedback[0].arn
    }
  }
  depends_on = [aws_sns_topic_policy.feedback, aws_sns_topic_subscription.feedback]
}
resource "aws_sqs_queue" "feedback" {
  count                     = local.mail
  name                      = "${local.name}-feedback"
  sqs_managed_sse_enabled   = true
  message_retention_seconds = 1209600
}
resource "aws_sqs_queue_policy" "feedback" {
  count     = local.mail
  queue_url = aws_sqs_queue.feedback[0].id
  policy = jsonencode({
    Version = "2012-10-17", Statement = [{
      Effect    = "Allow", Principal = { Service = "sns.amazonaws.com" }, Action = "sqs:SendMessage", Resource = aws_sqs_queue.feedback[0].arn,
      Condition = { ArnEquals = { "aws:SourceArn" = aws_sns_topic.feedback[0].arn } }
    }]
  })
}
resource "aws_sns_topic_subscription" "feedback" {
  count                = local.mail
  protocol             = "sqs"
  endpoint             = aws_sqs_queue.feedback[0].arn
  topic_arn            = aws_sns_topic.feedback[0].arn
  raw_message_delivery = true
  depends_on           = [aws_sqs_queue_policy.feedback]
}

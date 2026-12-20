# Thresholds are conservative pilot examples. Replace them from the service budget.
locals {
  alarms = merge(
    { for region, cert in aws_acm_certificate.site : "certificate-${region}" => {
      region    = region, ns = "AWS/CertificateManager", metric = "DaysToExpiry", dimensions = { CertificateArn = cert.arn },
      threshold = 21, stat = "Minimum", comparison = "LessThanThreshold", period = 86400
    } },
    local.cdn ? {
      edge_errors = { region = "us-east-1", ns = "AWS/CloudFront", metric = "5xxErrorRate", dimensions = { DistributionId = aws_cloudfront_distribution.site[0].id, Region = "Global" },
      threshold = 1, stat = "Average", comparison = "GreaterThanOrEqualToThreshold", period = 60 }
    } : {},
    local.static ? {} : {
      latency = { region = local.r.region, ns = "AWS/ApplicationELB", metric = "TargetResponseTime", dimensions = { LoadBalancer = aws_lb.app[0].arn_suffix },
      threshold = 2, stat = "Average", comparison = "GreaterThanThreshold", period = 60 }
      errors = { region = local.r.region, ns = "AWS/ApplicationELB", metric = "HTTPCode_Target_5XX_Count", dimensions = { LoadBalancer = aws_lb.app[0].arn_suffix },
      threshold = 5, stat = "Sum", comparison = "GreaterThanOrEqualToThreshold", period = 60 }
    },
    { for k, v in aws_ecs_service.app : "capacity-${k}" => {
      region    = local.r.region, ns = "AWS/ECS", metric = "CPUUtilization", dimensions = { ClusterName = aws_ecs_cluster.product[0].name, ServiceName = v.name },
      threshold = 85, stat = "Average", comparison = "GreaterThanThreshold", period = 60
    } },
    { for k, v in aws_db_instance.database : "storage-${k}" => {
      region    = local.r.region, ns = "AWS/RDS", metric = "FreeStorageSpace", dimensions = { DBInstanceIdentifier = v.identifier },
      threshold = 5368709120, stat = "Minimum", comparison = "LessThanThreshold", period = 300
    } },
    { for k, v in aws_db_instance.database : "connections-${k}" => {
      region    = local.r.region, ns = "AWS/RDS", metric = "DatabaseConnections", dimensions = { DBInstanceIdentifier = v.identifier },
      threshold = 80, stat = "Maximum", comparison = "GreaterThanThreshold", period = 300
    } },
    var.release.email_enabled ? {
      feedback = { region = local.r.region, ns = "AWS/SQS", metric = "ApproximateNumberOfMessagesVisible", dimensions = { QueueName = aws_sqs_queue.feedback[0].name },
      threshold = 1, stat = "Maximum", comparison = "GreaterThanOrEqualToThreshold", period = 60 }
    } : {}
  )
}
resource "aws_cloudwatch_metric_alarm" "service" {
  for_each            = local.alarms
  region              = each.value.region
  alarm_name          = "${local.name}-${each.key}"
  namespace           = each.value.ns
  metric_name         = each.value.metric
  dimensions          = each.value.dimensions
  comparison_operator = each.value.comparison
  threshold           = each.value.threshold
  statistic           = each.value.stat
  period              = each.value.period
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [each.value.region == local.r.region ? local.r.alert_topic_arn : local.r.edge_alert_topic_arn]
  ok_actions          = [each.value.region == local.r.region ? local.r.alert_topic_arn : local.r.edge_alert_topic_arn]
}

output "deployment" {
  description = "Declared release, not evidence of observed readiness."
  value = {
    project              = local.r.project
    environment          = local.r.environment
    account_id           = local.r.account_id
    region               = local.r.region
    hostname             = local.hostname
    traffic              = var.release.traffic
    active               = local.static ? null : var.release.active
    slots                = local.slots
    mail                 = var.release.mail
    configuration_sha256 = sha256(jsonencode({ release = var.release, database = var.database, registration = local.r, migration = var.migration }))
    database_selected    = try(var.database.selected, null)
    migration_digest     = try(var.migration.digest, null)
  }
}
output "inventory" {
  description = "Non-secret anchors for comparison with protected inventory and provider observations."
  value = {
    vpc          = one(aws_vpc.product[*].id)
    certificates = { for k, v in aws_acm_certificate.site : k => v.arn }
    alb          = one(aws_lb.app[*].arn)
    distribution = one(aws_cloudfront_distribution.site[*].id)
    site         = one(aws_s3_bucket.site[*].id)
    objects      = { for k, v in aws_s3_object.site : k => v.version_id }
    firewall     = aws_wafv2_web_acl.site.arn
    roles        = { for k, v in aws_iam_role.product : k => v.arn }
    tasks        = { for k, v in aws_ecs_task_definition.app : k => v.arn }
    services     = { for k, v in aws_ecs_service.app : k => v.id }
    schedule     = one(aws_scheduler_schedule.migration[*].arn)
    databases    = { for k, v in aws_db_instance.database : k => v.id }
    sender       = one(aws_sesv2_email_identity.sender[*].arn)
    feedback     = one(aws_sqs_queue.feedback[*].arn)
    alarms       = { for k, v in aws_cloudwatch_metric_alarm.service : k => v.arn }
  }
}

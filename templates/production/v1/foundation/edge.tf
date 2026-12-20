resource "aws_sns_topic" "edge" {
  for_each = var.registry.region == "us-east-1" ? {} : local.entries
  region   = "us-east-1"
  name     = "${each.key}-edge-alerts"
  tags     = { Project = each.value.project, Environment = each.value.environment }
}
resource "aws_sns_topic_subscription" "edge" {
  for_each  = aws_sns_topic.edge
  region    = "us-east-1"
  topic_arn = each.value.arn
  protocol  = "email"
  endpoint  = var.registry.alert_email
}

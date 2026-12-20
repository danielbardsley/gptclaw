locals {
  # Initial setup and rotation use an offline window. During a compatible
  # upgrade the existing service stays live until schema evidence is available.
  running_slots = var.migration == null ? local.slots : {
    for k, v in local.slots : k => v if var.migration.prior_schema == 1 && k == var.release.active
  }
  executions = local.static ? [] : concat(["execution"], local.migrate == 1 ? ["migration-execution"] : [])
  iam_roles  = toset(concat(local.executions, keys(local.slots), local.migrate == 1 ? ["scheduler"] : []))
  db_environment = var.release.database ? {
    PILOT_DB_NAME = "pilot"
    PILOT_DB_HOST = local.target.address
  } : {}
  logs = local.static ? null : {
    logDriver = "awslogs"
    options = {
      awslogs-group         = aws_cloudwatch_log_group.tasks[0].name
      awslogs-region        = local.r.region
      awslogs-stream-prefix = "release"
    }
  }
}

resource "aws_iam_role" "product" {
  for_each             = local.iam_roles
  name                 = "${local.name}-${each.key}"
  permissions_boundary = local.r.boundary_arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17", Statement = [{
      Effect    = "Allow", Action = "sts:AssumeRole"
      Principal = { Service = each.key == "scheduler" ? "scheduler.amazonaws.com" : "ecs-tasks.amazonaws.com" }
      Condition = {
        StringEquals = { "aws:SourceAccount" = local.r.account_id },
        ArnLike      = { "aws:SourceArn" = each.key == "scheduler" ? "arn:aws:scheduler:${local.r.region}:${local.r.account_id}:schedule-group/${local.name}" : "arn:aws:ecs:${local.r.region}:${local.r.account_id}:*" }
      }
    }]
  })
}

resource "aws_iam_role_policy" "execution" {
  for_each = toset(local.executions)
  name     = "pull-image-logs-and-runtime-bindings"
  role     = aws_iam_role.product[each.key].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
      { Effect = "Allow", Action = ["ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage"], Resource = local.registry_arn },
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.tasks[0].arn}:*" }
      ], var.release.database ? [{
        Effect = "Allow", Action = "secretsmanager:GetSecretValue"
        Resource = concat([aws_secretsmanager_secret.application["runtime"].arn],
          each.key == "execution" ? [aws_secretsmanager_secret.application["users"].arn] :
        [aws_secretsmanager_secret.application["migrator"].arn, local.target.master_user_secret[0].secret_arn])
    }] : [])
  })
}

# No sender or queue rights for the inactive task role.
resource "aws_iam_role_policy" "sender" {
  count      = var.release.mail == "off" ? 0 : 1
  role       = aws_iam_role.product[var.release.active].id
  name       = "receipt-and-feedback"
  depends_on = [aws_sesv2_email_identity_mail_from_attributes.sender, aws_sesv2_configuration_set_event_destination.feedback, aws_route53_record.dmarc]
  lifecycle {
    precondition {
      condition     = aws_sesv2_email_identity.sender[0].verified_for_sending_status && aws_sesv2_email_identity.sender[0].verification_status == "SUCCESS" && one(aws_sesv2_email_identity.sender[0].dkim_signing_attributes).status == "SUCCESS"
      error_message = "Keep delivery off until SES observes successful domain and DKIM verification."
    }
  }
  policy = jsonencode({
    Version = "2012-10-17", Statement = [
      { Effect = "Allow", Action = "ses:SendEmail", Resource = [aws_sesv2_email_identity.sender[0].arn, aws_sesv2_configuration_set.mail[0].arn],
      Condition = { StringEquals = { "ses:FromAddress" = local.sender } } },
      { Effect = "Allow", Action = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility"], Resource = aws_sqs_queue.feedback[0].arn }
    ]
  })
}

resource "aws_cloudwatch_log_group" "tasks" {
  count             = local.network
  name              = "/ecs/${local.name}"
  retention_in_days = 30
}
resource "aws_ecs_cluster" "product" {
  count = local.network
  name  = local.name
}
resource "aws_ecs_task_definition" "app" {
  for_each                 = local.slots
  family                   = "${local.name}-${each.key}"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.product["execution"].arn
  task_role_arn            = aws_iam_role.product[each.key].arn
  container_definitions = jsonencode([{
    name                   = "app"
    image                  = "${local.r.registry_url}@${each.value}"
    essential              = true
    readonlyRootFilesystem = true
    portMappings           = [{ containerPort = 8080, protocol = "tcp" }]
    logConfiguration       = local.logs
    environment = [for k, v in merge(local.db_environment, {
      PILOT_ENV               = local.r.environment
      PILOT_ORIGIN            = "https://${local.hostname}"
      PILOT_RELEASE           = each.value
      PILOT_MAIL              = each.key == var.release.active ? var.release.mail : "off"
      PILOT_SENDER            = var.release.email_enabled ? local.sender : ""
      PILOT_SES_CONFIG        = var.release.email_enabled ? aws_sesv2_configuration_set.mail[0].configuration_set_name : ""
      PILOT_FEEDBACK_QUEUE    = var.release.email_enabled ? aws_sqs_queue.feedback[0].url : ""
      PILOT_DB_USER           = var.release.database ? "pilot_runtime" : ""
      PILOT_SECRET_GENERATION = tostring(var.release.secret_generation)
    }) : { name = k, value = v }]
    secrets = var.release.database ? [
      { name = "PILOT_DB_PASSWORD", valueFrom = aws_secretsmanager_secret.application["runtime"].arn },
      { name = "PILOT_USERS", valueFrom = aws_secretsmanager_secret.application["users"].arn }
    ] : []
  }])
}

resource "aws_ecs_service" "app" {
  for_each                          = local.running_slots
  name                              = "${local.name}-${each.key}"
  cluster                           = aws_ecs_cluster.product[0].arn
  task_definition                   = aws_ecs_task_definition.app[each.key].arn
  desired_count                     = var.release.count
  launch_type                       = "FARGATE"
  platform_version                  = "1.4.0"
  wait_for_steady_state             = true
  health_check_grace_period_seconds = 60
  enable_ecs_managed_tags           = true
  propagate_tags                    = "SERVICE"
  deployment_circuit_breaker {
    enable   = true
    rollback = false
  }
  network_configuration {
    subnets          = local.task_subnets
    security_groups  = [aws_security_group.tier["tasks"].id]
    assign_public_ip = false
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.app[each.key].arn
    container_name   = "app"
    container_port   = 8080
  }
  lifecycle {
    ignore_changes = [desired_count]
  }
  depends_on = [aws_lb_listener_rule.probe, aws_iam_role_policy.execution, aws_iam_role_policy.sender, aws_route.default, aws_route_table_association.tier, aws_secretsmanager_secret_version.application, aws_sesv2_configuration_set_event_destination.feedback]
}
resource "aws_appautoscaling_target" "app" {
  for_each           = local.running_slots
  service_namespace  = "ecs"
  scalable_dimension = "ecs:service:DesiredCount"
  resource_id        = "service/${aws_ecs_cluster.product[0].name}/${aws_ecs_service.app[each.key].name}"
  min_capacity       = var.release.count
  max_capacity       = var.release.max_count
}
resource "aws_appautoscaling_policy" "cpu" {
  for_each           = aws_appautoscaling_target.app
  name               = "${local.name}-${each.key}-cpu"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = each.value.service_namespace
  scalable_dimension = each.value.scalable_dimension
  resource_id        = each.value.resource_id
  target_tracking_scaling_policy_configuration {
    target_value = 60
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}

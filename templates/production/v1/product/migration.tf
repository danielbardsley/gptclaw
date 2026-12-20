resource "aws_ecs_task_definition" "migration" {
  count                    = local.migrate
  family                   = "${local.name}-migration"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.product["migration-execution"].arn
  container_definitions = jsonencode([{
    name                   = "migration"
    image                  = "${local.r.registry_url}@${local.slots[var.migration.slot]}"
    command                = [var.migration.rotate ? "rotate" : "migrate"]
    essential              = true
    readonlyRootFilesystem = true
    logConfiguration       = local.logs
    environment = [for k, v in merge(local.db_environment, {
      PILOT_ENV                = local.r.environment
      PILOT_DB_USER            = "pilot_admin"
      PILOT_RUNTIME_USER       = "pilot_runtime"
      PILOT_MIGRATOR_USER      = "pilot_migrator"
      PILOT_MIGRATION_ID       = var.migration.digest
      PILOT_SCHEMA             = tostring(var.migration.prior_schema)
      PILOT_BACKUP_ID          = var.migration.backup_id
      PILOT_BACKUP_VERIFIED_AT = tostring(var.migration.backup_verified_at)
      PILOT_SECRET_GENERATION  = tostring(var.release.secret_generation)
    }) : { name = k, value = v }]
    secrets = concat([
      { name = "PILOT_DB_PASSWORD", valueFrom = "${local.target.master_user_secret[0].secret_arn}:password::" },
      { name = "PILOT_RUNTIME_PASSWORD", valueFrom = aws_secretsmanager_secret.application["runtime"].arn },
      { name = "PILOT_MIGRATOR_PASSWORD", valueFrom = aws_secretsmanager_secret.application["migrator"].arn }
      ], var.migration.rotate ? [
      { name = "PILOT_PREVIOUS_RUNTIME_PASSWORD", valueFrom = "${aws_secretsmanager_secret.application["runtime"].arn}::AWSPREVIOUS:" },
      { name = "PILOT_PREVIOUS_MIGRATOR_PASSWORD", valueFrom = "${aws_secretsmanager_secret.application["migrator"].arn}::AWSPREVIOUS:" }
    ] : [])
  }])
}

resource "aws_iam_role_policy" "schedule" {
  count = local.migrate
  role  = aws_iam_role.product["scheduler"].id
  name  = "one-migration"
  policy = jsonencode({
    Version = "2012-10-17", Statement = [
      { Effect = "Allow", Action = "ecs:RunTask", Resource = aws_ecs_task_definition.migration[0].arn,
      Condition = { ArnEquals = { "ecs:cluster" = aws_ecs_cluster.product[0].arn } } },
      { Effect = "Allow", Action = "iam:PassRole", Resource = aws_iam_role.product["migration-execution"].arn,
      Condition = { StringEquals = { "iam:PassedToService" = "ecs-tasks.amazonaws.com" } } }
    ]
  })
}
resource "aws_scheduler_schedule_group" "migration" {
  count = local.migrate
  name  = local.name
}
resource "aws_scheduler_schedule" "migration" {
  count                        = local.migrate
  group_name                   = aws_scheduler_schedule_group.migration[0].name
  name                         = "${local.name}-${substr(var.migration.digest, 0, 16)}"
  schedule_expression          = "at(${var.migration.at})"
  schedule_expression_timezone = "UTC"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = aws_ecs_cluster.product[0].arn
    role_arn = aws_iam_role.product["scheduler"].arn
    retry_policy {
      maximum_event_age_in_seconds = 60
      maximum_retry_attempts       = 0
    }
    ecs_parameters {
      task_definition_arn = aws_ecs_task_definition.migration[0].arn
      launch_type         = "FARGATE"
      task_count          = 1
      network_configuration {
        subnets          = local.task_subnets
        security_groups  = [aws_security_group.tier["tasks"].id]
        assign_public_ip = false
      }
    }
  }
  depends_on = [aws_iam_role_policy.schedule, aws_iam_role_policy.execution, aws_secretsmanager_secret_version.application, aws_route.default, aws_route_table_association.tier]
}

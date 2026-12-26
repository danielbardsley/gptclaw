resource "tfe_project" "product" {
  count        = local.connected ? 1 : 0
  organization = var.initial.organization
  name         = local.hcp_project
  lifecycle { prevent_destroy = true }
}

resource "tfe_workspace" "product" {
  count                  = local.connected ? 1 : 0
  organization           = var.initial.organization
  name                   = local.workspace
  project_id             = tfe_project.product[0].id
  working_directory      = "product"
  terraform_version      = "1.16.5"
  auto_apply             = true
  auto_apply_run_trigger = false
  allow_destroy_plan     = false
  force_delete           = false
  speculative_enabled    = false
  file_triggers_enabled  = true
  # The registration workflow submits the initial exact VCS revision after
  # checking all bindings. No automatic queue on creation.
  queue_all_runs = false
  vcs_repo {
    identifier                 = local.repository
    branch                     = "terraform/production"
    github_app_installation_id = var.project.hcp_installation_id
  }
  lifecycle { prevent_destroy = true }
}

resource "tfe_workspace_settings" "product" {
  count                     = local.connected ? 1 : 0
  workspace_id              = tfe_workspace.product[0].id
  execution_mode            = "remote"
  global_remote_state       = false
  project_remote_state      = false
  remote_state_consumer_ids = []
  lifecycle { prevent_destroy = true }
}

resource "tfe_variable" "dynamic" {
  for_each = local.connected ? {
    TFC_AWS_PROVIDER_AUTH  = "true"
    TFC_AWS_PLAN_ROLE_ARN  = aws_iam_role.identity["plan"].arn
    TFC_AWS_APPLY_ROLE_ARN = aws_iam_role.identity["apply"].arn
  } : {}
  workspace_id = tfe_workspace.product[0].id
  category     = "env"
  key          = each.key
  value        = each.value
  depends_on   = [tfe_workspace_settings.product]
  lifecycle { prevent_destroy = true }
}

resource "tfe_notification_configuration" "owner" {
  count            = local.connected ? 1 : 0
  workspace_id     = tfe_workspace.product[0].id
  name             = "enrolment-owner"
  destination_type = "email"
  email_user_ids   = [var.project.notification_user_id]
  enabled          = true
  triggers         = ["run:completed", "run:errored"]
  lifecycle { prevent_destroy = true }
}

output "bindings" {
  value = merge({
    PUBLISHER_ROLE_ARN   = aws_iam_role.identity["publisher"].arn
    PUBLISHER_SECRET_ARN = aws_secretsmanager_secret.publisher.arn
    ENROLMENT_SHA256     = var.project.registration_sha256
    }, local.active ? {
    PUBLISHER_APP_ID            = tostring(var.project.publisher_app_id)
    PUBLISHER_INSTALLATION_ID   = tostring(var.project.installation_id)
    BUILD_ROLE                  = aws_iam_role.identity["build"].arn
    REGISTRY                    = "${var.initial.account_id}.dkr.ecr.${var.initial.region}.amazonaws.com/build/${var.id}"
    AWS_REGION                  = var.initial.region
    PROJECT_OWNER_ID            = tostring(var.project.owner_id)
    RELEASE_OPERATOR_ID         = tostring(var.project.operator_id)
    RELEASE_REPOSITORY_ID       = tostring(var.project.repository_id)
    PRODUCTION_HCP_ORG          = var.initial.organization
    PRODUCTION_HCP_WORKSPACE    = tfe_workspace.product[0].name
    PRODUCTION_HCP_WORKSPACE_ID = tfe_workspace.product[0].id
    READBACK_ROLE_ARN           = aws_iam_role.identity["read"].arn
    ENROLMENT_BINDING_SHA256    = var.project.binding_sha256
  } : {})
  depends_on = [aws_iam_role_policy.grant, aws_secretsmanager_secret_version.publisher, tfe_variable.dynamic, tfe_notification_configuration.owner]
}

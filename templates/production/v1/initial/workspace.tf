resource "tfe_project" "foundation" {
  organization = var.initial.organization
  name         = local.workspace
  depends_on   = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "tfe_workspace" "foundation" {
  organization       = var.initial.organization
  name               = local.workspace
  project_id         = tfe_project.foundation.id
  working_directory  = "foundation"
  terraform_version  = "1.16.5"
  auto_apply         = false
  allow_destroy_plan = false
  queue_all_runs     = false
  force_delete       = false
  lifecycle { prevent_destroy = true }
}

resource "tfe_workspace_settings" "foundation" {
  workspace_id              = tfe_workspace.foundation.id
  execution_mode            = "remote"
  global_remote_state       = false
  project_remote_state      = false
  remote_state_consumer_ids = []
  lifecycle { prevent_destroy = true }
}

resource "tfe_variable" "dynamic" {
  for_each = {
    TFC_AWS_PROVIDER_AUTH  = "true"
    TFC_AWS_PLAN_ROLE_ARN  = aws_iam_role.phase["plan"].arn
    TFC_AWS_APPLY_ROLE_ARN = aws_iam_role.phase["apply"].arn
  }
  workspace_id = tfe_workspace.foundation.id
  category     = "env"
  key          = each.key
  value        = each.value
  depends_on   = [tfe_workspace_settings.foundation, aws_iam_role_policy_attachment.phase]
  lifecycle { prevent_destroy = true }
}

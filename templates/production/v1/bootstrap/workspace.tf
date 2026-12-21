resource "tfe_project" "foundation" {
  organization = local.target.organization
  name         = local.workspace
  depends_on   = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "tfe_workspace" "foundation" {
  organization       = local.target.organization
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

resource "tfe_policy" "foundation" {
  organization = local.target.organization
  name         = "gptclaw-foundation-v1"
  kind         = "opa"
  enforce_mode = "mandatory"
  query        = "data.gptclaw.deny"
  policy       = file("${path.module}/../foundation/launch.rego")
  depends_on   = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "tfe_policy_set" "foundation" {
  organization  = local.target.organization
  name          = "gptclaw-foundation-v1"
  kind          = "opa"
  overridable   = false
  policy_ids    = [tfe_policy.foundation.id]
  workspace_ids = [tfe_workspace.foundation.id]
  lifecycle { prevent_destroy = true }
}

resource "tfe_team" "phase" {
  for_each                      = local.phases
  organization                  = local.target.organization
  name                          = "${local.workspace}-${each.key}"
  allow_member_token_management = false
  depends_on                    = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "tfe_team_access" "phase" {
  for_each     = local.phases
  team_id      = tfe_team.phase[each.key].id
  workspace_id = tfe_workspace.foundation.id
  permissions {
    runs              = each.key
    variables         = "none"
    state_versions    = "none"
    sentinel_mocks    = "none"
    workspace_locking = false
    run_tasks         = false
    policy_overrides  = false
  }
  depends_on = [tfe_workspace_settings.foundation, tfe_policy_set.foundation]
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
}

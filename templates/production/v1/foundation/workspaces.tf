resource "tfe_project" "app" {
  for_each     = var.registry.projects
  organization = var.registry.organization
  name         = "launch-${each.key}"
}
resource "tfe_workspace" "app" {
  for_each           = local.entries
  organization       = var.registry.organization
  name               = each.key
  project_id         = tfe_project.app[each.value.project].id
  terraform_version  = "1.16.5"
  auto_apply         = false
  allow_destroy_plan = false
  working_directory  = "product"
  queue_all_runs     = false
  lifecycle { prevent_destroy = true }
}
resource "tfe_team" "phase" {
  for_each     = local.phases
  organization = var.registry.organization
  name         = "launch-${each.key}"
}
resource "tfe_team_access" "phase" {
  for_each     = local.phases
  workspace_id = tfe_workspace.app[each.value.name].id
  team_id      = tfe_team.phase[each.key].id
  permissions {
    runs              = each.value.phase
    variables         = "none"
    state_versions    = "none"
    sentinel_mocks    = "none"
    workspace_locking = false
    run_tasks         = false
    policy_overrides  = false
  }
}

locals {
  bindings = merge({}, [for k, e in local.entries : {
    for key, value in {
      TFC_AWS_PROVIDER_AUTH  = "true"
      TFC_AWS_PLAN_ROLE_ARN  = aws_iam_role.phase["${k}-plan"].arn
      TFC_AWS_APPLY_ROLE_ARN = aws_iam_role.phase["${k}-apply"].arn
    } : "${k}-${key}" => { name = k, key = key, value = value }
  }]...)
  registration = {
    for k, e in local.entries : k => {
      project                  = e.project
      environment              = e.environment
      region                   = var.registry.region
      account_id               = var.registry.account_id
      zone_id                  = aws_route53_zone.zone[k].zone_id
      zone_name                = e.zone_name
      cidr                     = e.cidr
      registry_url             = aws_ecr_repository.build[e.project].repository_url
      boundary_arn             = aws_iam_policy.runtime[k].arn
      alert_topic_arn          = aws_sns_topic.alerts[k].arn
      edge_alert_topic_arn     = var.registry.region == "us-east-1" ? aws_sns_topic.alerts[k].arn : aws_sns_topic.edge[k].arn
      origin_access_control_id = e.static ? aws_cloudfront_origin_access_control.site[k].id : ""
    }
  }
}
resource "tfe_variable" "binding" {
  for_each     = local.bindings
  key          = each.value.key
  value        = each.value.value
  category     = "env"
  workspace_id = tfe_workspace.app[each.value.name].id
}
output "registrations" {
  description = "Export only the approved environment's non-secret entry to its reviewed deployment record."
  value       = local.registration
}

locals {
  gates = merge(
    { for k, v in local.phases : k => {
      repository = v.repository, project = v.project, gate = "${v.environment}-${v.phase}"
    } if var.registry.projects[v.project].operator_id == null },
    { for id, p in var.registry.projects : "${id}-build" => {
      repository = p.repository, project = id, gate = "build"
    } if p.operator_id == null }
  )
}
resource "github_repository_environment" "gate" {
  for_each            = local.gates
  repository          = each.value.repository
  environment         = each.value.gate
  prevent_self_review = true
  can_admins_bypass   = false
  reviewers {
    users = var.registry.projects[each.value.project].reviewers
  }
  deployment_branch_policy {
    protected_branches     = false
    custom_branch_policies = true
  }
}
resource "github_repository_environment_deployment_policy" "main" {
  for_each       = local.gates
  repository     = each.value.repository
  environment    = github_repository_environment.gate[each.key].environment
  branch_pattern = "main"
}
locals {
  build_values = { for project in keys(var.registry.projects) : project => {
    BUILD_ROLE = aws_iam_role.build[project].arn
    REGISTRY   = aws_ecr_repository.build[project].repository_url
    AWS_REGION = var.registry.region
  } }
  deployment_values = { for name in keys(local.entries) : name => {
    HCP_ORG          = var.registry.organization
    HCP_WORKSPACE    = name
    HCP_WORKSPACE_ID = tfe_workspace.app[name].id
    REGISTRATION_SHA = sha256(jsonencode(local.registration[name]))
  } }
  gh_config = merge({}, [for k, gate in local.gates : {
    for key, value in(gate.gate == "build" ? local.build_values[gate.project] : local.deployment_values[local.phases[k].name]) :
    "${k}-${key}" => { gate = k, key = key, value = value }
  }]...)
  # Repository variables share a namespace across all environments and phases.
  operator_values = { for project, p in local.sole_projects : project => merge(
    local.build_values[project],
    {
      PROJECT_OWNER_ID      = tostring(p.github_identity.owner_id)
      RELEASE_OPERATOR_ID   = tostring(p.operator_id)
      RELEASE_REPOSITORY_ID = tostring(p.github_identity.repository_id)
    },
    [for env in keys(p.environments) : {
      for key, value in local.deployment_values["${project}-${env}"] : "${upper(env)}_${key}" => value
    }]...
  ) }
  operator_config = merge({}, [for project, config in local.operator_values : {
    for key, value in config : "${project}-${key}" => { project = project, key = key, value = value }
  }]...)
}

resource "github_actions_variable" "operator" {
  for_each      = local.operator_config
  repository    = data.github_repository.project[each.value.project].name
  variable_name = each.value.key
  value         = each.value.value
}

resource "github_actions_environment_variable" "contract" {
  for_each      = local.gh_config
  repository    = local.gates[each.value.gate].repository
  environment   = github_repository_environment.gate[each.value.gate].environment
  variable_name = each.value.key
  value         = each.value.value
}

resource "tfe_workspace_settings" "app" {
  for_each             = local.entries
  workspace_id         = tfe_workspace.app[each.key].id
  global_remote_state  = false
  project_remote_state = false
  execution_mode       = "remote"
}

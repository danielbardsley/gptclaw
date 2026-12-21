resource "github_repository_environment" "gate" {
  for_each            = local.phases
  repository          = local.target.repository
  environment         = "foundation-${each.key}"
  prevent_self_review = true
  can_admins_bypass   = false
  reviewers {
    users = local.target.reviewers
  }
  deployment_branch_policy {
    protected_branches     = false
    custom_branch_policies = true
  }
  depends_on = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "github_repository_environment_deployment_policy" "main" {
  for_each       = local.phases
  repository     = local.target.repository
  environment    = github_repository_environment.gate[each.key].environment
  branch_pattern = "main"
  lifecycle { prevent_destroy = true }
}

locals {
  contract = {
    HCP_ORG            = local.target.organization
    HCP_WORKSPACE      = local.workspace
    HCP_WORKSPACE_ID   = tfe_workspace.foundation.id
    FOUNDATION_ACCOUNT = local.target.account_id
    FOUNDATION_REGION  = local.target.region
  }
  variables = merge([for phase in keys(local.phases) : {
    for key, value in local.contract : "${phase}-${key}" => { phase = phase, key = key, value = value }
  }]...)
}

resource "github_actions_environment_variable" "contract" {
  for_each      = local.variables
  repository    = local.target.repository
  environment   = github_repository_environment.gate[each.value.phase].environment
  variable_name = each.value.key
  value         = each.value.value
  depends_on    = [github_repository_environment_deployment_policy.main]
}

variable "sealed_phase_tokens" {
  description = "Protected administrative HCP input. Leave empty until the independent issuer can bind both established gates."
  type        = map(object({ key_id = string, ciphertext = string }))
  default     = {}
  nullable    = false
  sensitive   = true
  validation {
    condition = length(var.sealed_phase_tokens) == 0 || (
      toset(keys(var.sealed_phase_tokens)) == toset(["plan", "apply"]) &&
      length(distinct([for v in values(var.sealed_phase_tokens) : v.ciphertext])) == 2 &&
      alltrue([for v in values(var.sealed_phase_tokens) :
        length(v.key_id) > 0 && length(v.ciphertext) % 4 == 0 &&
        can(regex("^[A-Za-z0-9+/]{65,}={0,2}$", v.ciphertext))
      ])
    )
    error_message = "Leave both gates unbound or provide distinct environment-sealed plan and apply credentials."
  }
}

# Look up the existing gates by their independently known names at plan time.
# A first run cannot seal a credential under a key that has yet to be created.
locals {
  bindings = setintersection(nonsensitive(toset(keys(var.sealed_phase_tokens))), toset(keys(local.phases)))
}

data "github_actions_environment_public_key" "existing" {
  for_each    = local.bindings
  repository  = local.target.repository
  environment = "foundation-${each.key}"
}

resource "github_actions_environment_secret" "phase" {
  for_each        = local.bindings
  repository      = local.target.repository
  environment     = github_repository_environment.gate[each.key].environment
  secret_name     = "HCP_TOKEN"
  key_id          = var.sealed_phase_tokens[each.key].key_id
  value_encrypted = var.sealed_phase_tokens[each.key].ciphertext
  depends_on = [
    github_actions_environment_variable.contract, tfe_team_access.phase,
    aws_iam_role_policy_attachment.phase, tfe_variable.dynamic
  ]
  lifecycle {
    precondition {
      condition     = var.sealed_phase_tokens[each.key].key_id == data.github_actions_environment_public_key.existing[each.key].key_id
      error_message = "The phase credential must be sealed to this existing GitHub environment's current key."
    }
  }
}

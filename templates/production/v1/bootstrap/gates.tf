locals {
  reviewed_phases = local.sole ? {} : local.phases
}

resource "github_repository_environment" "gate" {
  for_each            = local.reviewed_phases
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
  for_each       = local.reviewed_phases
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
  variables = merge({}, [for phase in keys(local.reviewed_phases) : {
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

# Sole operators use repository variables and phase-specific
# secrets. The sole owner trusts all repository writers and workflow code.
resource "github_actions_variable" "operator" {
  for_each = local.sole ? merge({
    PROJECT_OWNER_ID      = tostring(local.target.github_owner_id)
    RELEASE_OPERATOR_ID   = tostring(local.target.operator_id)
    RELEASE_REPOSITORY_ID = tostring(local.target.repository_id)
    }, local.target.public_foundation ? {
    PUBLIC_FOUNDATION = "true"
    FOUNDATION_TARGET_SHA = sha256(join("\n", [
      local.target.account_id, local.target.region, local.target.organization,
      local.workspace, tfe_workspace.foundation.id
    ]))
    } : {
    FOUNDATION_HCP_ORG          = local.target.organization
    FOUNDATION_HCP_WORKSPACE    = local.workspace
    FOUNDATION_HCP_WORKSPACE_ID = tfe_workspace.foundation.id
    FOUNDATION_ACCOUNT          = local.target.account_id
    FOUNDATION_REGION           = local.target.region
  }) : {}
  repository    = local.target.repository
  variable_name = each.key
  value         = each.value
  depends_on    = [terraform_data.admission]
}

variable "sealed_phase_tokens" {
  description = "Protected administrative HCP input. Leave empty until the independent issuer can bind both phases."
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
    error_message = "Leave both phases unbound or provide distinct sealed plan and apply credentials."
  }
}

variable "sealed_foundation_records" {
  description = "Optional protected administrative HCP input for the public GptClaw repository. The issuer seals the records independently of phase credentials."
  type        = object({ key_id = string, ciphertext = string })
  sensitive   = true
  default     = null

  validation {
    # Base64 of 32 KiB plus the 48-byte sealed-box overhead requires 43,756
    # characters, including at least one padding character at the limit.
    condition = var.sealed_foundation_records == null ? true : try(
      var.management.public_foundation &&
      length(trimspace(var.sealed_foundation_records.key_id)) > 0 &&
      length(trimsuffix(var.sealed_foundation_records.ciphertext, "=")) <= 43755 &&
      length(var.sealed_foundation_records.ciphertext) % 4 == 0 &&
      can(regex("^[A-Za-z0-9+/]{65,}={0,2}$", var.sealed_foundation_records.ciphertext)), false
    )
    error_message = "Only the public GptClaw foundation accepts sealed records. Supply a key ID and base64 ciphertext for at most 32 KiB of records."
  }
}

# Look up the existing gates by their independently known names at plan time.
# A first run cannot seal a credential under a key that has yet to be created.
locals {
  bound_phases      = setintersection(nonsensitive(toset(keys(var.sealed_phase_tokens))), toset(keys(local.phases)))
  bindings          = local.sole ? toset([]) : local.bound_phases
  operator_bindings = local.sole ? local.bound_phases : toset([])
  bind_records      = local.target.public_foundation && nonsensitive(var.sealed_foundation_records != null)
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

data "github_actions_public_key" "operator" {
  count      = length(local.operator_bindings) > 0 || local.bind_records ? 1 : 0
  repository = local.target.repository
}

resource "github_actions_secret" "operator" {
  for_each        = local.operator_bindings
  repository      = local.target.repository
  secret_name     = "FOUNDATION_${upper(each.key)}_HCP_TOKEN"
  key_id          = var.sealed_phase_tokens[each.key].key_id
  value_encrypted = var.sealed_phase_tokens[each.key].ciphertext
  depends_on = [
    github_actions_variable.operator, tfe_team_access.phase,
    aws_iam_role_policy_attachment.phase, tfe_variable.dynamic
  ]
  lifecycle {
    precondition {
      condition     = var.sealed_phase_tokens[each.key].key_id == data.github_actions_public_key.operator[0].key_id
      error_message = "Seal both credentials to the management repository's current Actions key."
    }
  }
}

resource "github_actions_secret" "foundation_records" {
  count           = local.bind_records ? 1 : 0
  repository      = local.target.repository
  secret_name     = "FOUNDATION_RECORDS"
  key_id          = var.sealed_foundation_records.key_id
  value_encrypted = var.sealed_foundation_records.ciphertext
  depends_on      = [github_actions_variable.operator]
  lifecycle {
    precondition {
      condition     = var.sealed_foundation_records.key_id == data.github_actions_public_key.operator[0].key_id
      error_message = "Seal the foundation records to the current GptClaw repository Actions key."
    }
  }
}

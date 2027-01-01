# Complete non-secret registration, reconciled under the account lock by the
# workflow before each stage. The packager adds one static GitHub provider
# alias and repository module per project for variable setup only.
variable "projects" {
  nullable = false
  default  = {}
  type = map(object({
    repository           = string
    github_owner         = string
    owner_id             = number
    repository_id        = number
    operator_id          = number
    publisher_app_id     = number
    installation_id      = number
    key_version          = number
    hcp_installation_id  = string
    notification_user_id = string
    subject              = string
    publisher_workflow   = string
    stage                = string
    registration_sha256  = string
    binding_sha256       = string
  }))

  validation {
    condition = alltrue([for id, p in var.projects : (
      can(regex("^[a-z][a-z0-9]{2,11}$", id)) &&
      can(regex("^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}$", p.github_owner)) &&
      can(regex("^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}$", p.repository)) &&
      lower(p.repository) != "gptclaw" &&
      p.owner_id == p.operator_id && p.key_version == 1 &&
      alltrue([for n in [p.owner_id, p.repository_id, p.publisher_app_id, p.installation_id] :
        n > 0 && floor(n) == n
      ]) &&
      can(regex("^ghain-[A-Za-z0-9]+$", p.hcp_installation_id)) &&
      can(regex("^user-[A-Za-z0-9]+$", p.notification_user_id)) &&
      contains(["publisher", "connected", "ecr", "active"], p.stage) &&
      can(regex("^[a-f0-9]{64}$", p.registration_sha256)) &&
      can(regex("^[a-f0-9]{64}$", p.binding_sha256)) &&
      contains([
        "repo:${p.github_owner}/${p.repository}:ref:refs/heads/main",
        "repo:${p.github_owner}@${p.owner_id}/${p.repository}@${p.repository_id}:ref:refs/heads/main"
      ], p.subject) &&
      can(regex("^${p.github_owner}/gptclaw/[.]github/workflows/enrolment-publish[.]yml@[a-f0-9]{40}$", p.publisher_workflow))
    )])
    error_message = "Pin one private main subject, exact reusable workflow, owner, HCP installation and approved stage per project."
  }
  validation {
    condition = alltrue([for identifiers in [
      [for p in var.projects : lower("${p.github_owner}/${p.repository}")],
      [for p in var.projects : tostring(p.repository_id)],
      [for p in var.projects : tostring(p.publisher_app_id)],
      [for p in var.projects : tostring(p.installation_id)],
    ] : length(distinct(identifiers)) == length(var.projects)])
    error_message = "Use a distinct private repository, publisher App and installation per project."
  }
}

variable "github_tokens" {
  description = "Ephemeral per-repository variable setup tokens for the repository aliases. Keep these separate from publisher credentials."
  type        = map(string)
  default     = {}
  nullable    = false
  sensitive   = true
  ephemeral   = true
  validation {
    condition = (
      length(distinct(values(var.github_tokens))) == length(var.github_tokens) &&
      alltrue([for id, token in var.github_tokens : contains(keys(var.projects), id) && length(trimspace(token)) > 0])
    )
    error_message = "Provide distinct temporary variable credentials only for registered repository aliases."
  }
}

variable "publisher_keys" {
  description = "One-time App signing key for first creation. Omit the variable for refresh."
  type        = map(string)
  default     = null
  sensitive   = true
  ephemeral   = true
  # The continuation workflow requires this input only for initial publisher setup.
  # Reject an explicit empty mapping while allowing a keyless refresh.
  validation {
    condition = var.publisher_keys == null ? true : (
      length(var.publisher_keys) == 1 && alltrue([for id, key in var.publisher_keys :
        try(var.projects[id].stage == "publisher" && length(trimspace(key)) > 0, false)
      ])
    )
    error_message = "Supply signing material only for the publisher being created."
  }
}

locals {
  github_issuer = "arn:aws:iam::${var.initial.account_id}:oidc-provider/token.actions.githubusercontent.com"
}

# Existing issuers stay externally owned. Only the separate account phase
# can add this protected address to the accepted inventory.
variable "manage_github_issuer" {
  type     = bool
  default  = false
  nullable = false
}

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.manage_github_issuer ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  depends_on     = [terraform_data.admission]

  lifecycle { prevent_destroy = true }
}

data "aws_iam_openid_connect_provider" "github" {
  count = length(var.projects) > 0 && !var.manage_github_issuer ? 1 : 0
  arn   = local.github_issuer
  lifecycle {
    postcondition {
      condition     = contains(self.client_id_list, "sts.amazonaws.com")
      error_message = "Verify the existing GitHub issuer and STS audience."
    }
  }
}

module "project" {
  source        = "./project"
  for_each      = var.projects
  id            = each.key
  project       = each.value
  initial       = var.initial
  github_issuer = local.github_issuer
  hcp_issuer    = local.issuer
  publisher_key = var.publisher_keys == null ? "" : lookup(var.publisher_keys, each.key, "")
  depends_on    = [terraform_data.admission, data.aws_iam_openid_connect_provider.github, aws_iam_openid_connect_provider.github]
}

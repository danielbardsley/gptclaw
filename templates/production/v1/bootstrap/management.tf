# This root belongs to the pre-existing account operator. Nothing it creates
# can bootstrap the administrative workspace, credentials or policy grants.
variable "management" {
  description = "Approved foundation target and existing operator-controlled trust and permissions."
  nullable    = false
  type = object({
    account_id        = string
    region            = string
    organization      = string
    github_owner      = string
    repository        = string
    repository_id     = number
    reviewers         = optional(set(number), [])
    operator_id       = optional(number)
    github_owner_id   = optional(number)
    public_foundation = optional(bool, false)
    hcp_issuer_arn    = string
    boundary_arn      = string
    plan_policy_arn   = string
    apply_policy_arn  = string
  })

  validation {
    condition = (
      can(regex("^[0-9]{12}$", var.management.account_id)) &&
      can(regex("^[a-z]{2}-[a-z]+-[0-9]+$", var.management.region)) &&
      can(regex("^[A-Za-z0-9_-]+$", var.management.organization)) &&
      can(regex("^[A-Za-z0-9-]+$", var.management.github_owner)) &&
      can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$", var.management.repository)) &&
      var.management.repository_id > 0 && floor(var.management.repository_id) == var.management.repository_id &&
      (var.management.operator_id == null ? (
        length(var.management.reviewers) >= 1 && length(var.management.reviewers) <= 6 &&
        alltrue([for id in var.management.reviewers : id > 0 && floor(id) == id])
        ) : (
        length(var.management.reviewers) == 0 &&
        var.management.operator_id > 0 && floor(var.management.operator_id) == var.management.operator_id &&
        var.management.operator_id == var.management.github_owner_id
      ))
    )
    error_message = "Provide the account, region, HCP organization and management repository with numeric ID. Choose either one to six reviewers or a sole operator whose numeric ID matches the repository owner."
  }

  validation {
    condition = !var.management.public_foundation || (
      var.management.repository == "gptclaw" &&
      var.management.repository_id == 1358399482 &&
      var.management.github_owner_id == 8332832 &&
      var.management.operator_id == var.management.github_owner_id
    )
    error_message = "The public foundation option is reserved for the original GptClaw repository and its sole owner."
  }

  validation {
    condition = (
      var.management.hcp_issuer_arn == "arn:aws:iam::${var.management.account_id}:oidc-provider/app.terraform.io" &&
      length(distinct([var.management.plan_policy_arn, var.management.apply_policy_arn, var.management.boundary_arn])) == 3 &&
      alltrue([for arn in [var.management.plan_policy_arn, var.management.apply_policy_arn, var.management.boundary_arn] :
        can(regex("^arn:aws:iam::${var.management.account_id}:policy/([A-Za-z0-9+=,.@_-]+/)*[A-Za-z0-9+=,.@_-]+$", arn))
      ])
    )
    error_message = "Use the account's existing HCP issuer, two distinct customer-managed phase policies and a separate management boundary in that same account."
  }
}

# The dedicated GptClaw workflow supplies this request in its configuration
# archive. Existing independent administrative pipelines can omit it.
variable "bootstrap_request" {
  type    = object({ phase = string, management_sha256 = string })
  default = null

  validation {
    condition = var.bootstrap_request == null ? true : (
      var.management.public_foundation &&
      var.bootstrap_request.management_sha256 == sha256(jsonencode(var.management))
    )
    error_message = "A bootstrap request must match the approved public GptClaw management configuration."
  }
  validation {
    condition = var.bootstrap_request == null ? true : (
      (var.bootstrap_request.phase == "trust" && length(var.sealed_phase_tokens) == 0 && var.sealed_foundation_records == null) ||
      (var.bootstrap_request.phase == "tokens" && length(var.sealed_phase_tokens) == 2 && var.sealed_foundation_records == null) ||
      (var.bootstrap_request.phase == "records" && length(var.sealed_phase_tokens) == 2 && var.sealed_foundation_records != null)
    )
    error_message = "Use trust without bindings, tokens with both phase credentials only, or records with both credentials and the sealed foundation records."
  }
}

locals {
  target    = var.management
  sole      = local.target.operator_id != null
  workspace = "gptclaw-foundation-${local.target.account_id}"
  phases = {
    plan  = local.target.plan_policy_arn
    apply = local.target.apply_policy_arn
  }
}

data "aws_caller_identity" "operator" {}
data "aws_iam_openid_connect_provider" "hcp" {
  arn = local.target.hcp_issuer_arn
}
data "github_repository" "management" {
  full_name = "${local.target.github_owner}/${local.target.repository}"
}

resource "terraform_data" "admission" {
  input = local.workspace
  lifecycle {
    precondition {
      condition = (
        data.aws_caller_identity.operator.account_id == local.target.account_id &&
        !can(regex(
          ":assumed-role/gptclaw-(foundation-(plan|apply)|dev-host|dev-hcp-(plan|apply))/",
          data.aws_caller_identity.operator.arn
        )) &&
        contains(data.aws_iam_openid_connect_provider.hcp.client_id_list, "aws.workload.identity")
      )
      error_message = "Use the independent administrative path for the selected account with the approved HCP workload audience."
    }
    precondition {
      condition = (
        data.github_repository.management.repo_id == local.target.repository_id &&
        data.github_repository.management.full_name == "${local.target.github_owner}/${local.target.repository}" &&
        data.github_repository.management.default_branch == "main" &&
        (!local.sole || data.github_repository.management.visibility == (local.target.public_foundation ? "public" : "private")) &&
        !data.github_repository.management.archived &&
        !data.github_repository.management.fork
      )
      error_message = "The approved management repository must match its original ID, owner and name and use main as the default branch. Sole operators must use a private repository unless explicitly enrolling the public GptClaw foundation."
    }
  }
}

resource "aws_iam_role" "phase" {
  for_each             = local.phases
  name                 = "gptclaw-foundation-${each.key}"
  permissions_boundary = local.target.boundary_arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.target.hcp_issuer_arn }
      Condition = { StringEquals = {
        "app.terraform.io:aud" = "aws.workload.identity"
        "app.terraform.io:sub" = "organization:${local.target.organization}:project:${local.workspace}:workspace:${local.workspace}:run_phase:${each.key}"
      } }
    }]
  })
  depends_on = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "aws_iam_role_policy_attachment" "phase" {
  for_each   = local.phases
  role       = aws_iam_role.phase[each.key].name
  policy_arn = each.value
}

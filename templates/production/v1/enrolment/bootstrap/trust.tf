variable "initial" {
  description = "Approved account, HCP organization and exact temporary administrator identity for continued administration."
  nullable    = false
  type = object({
    account_id        = string
    region            = string
    organization      = string
    administrator_arn = string
  })

  validation {
    condition = (
      can(regex("^[0-9]{12}$", var.initial.account_id)) &&
      can(regex("^[a-z]{2}-[a-z]+-[0-9]+$", var.initial.region)) &&
      can(regex("^[A-Za-z0-9_-]+$", var.initial.organization)) &&
      (
        can(regex("^arn:aws:sts::${var.initial.account_id}:assumed-role/[A-Za-z0-9+=,.@_-]{1,64}/[A-Za-z0-9+=,.@_-]{2,64}$", var.initial.administrator_arn)) ||
        can(regex("^arn:aws:iam::${var.initial.account_id}:user/([A-Za-z0-9+=,.@_-]+/)*[A-Za-z0-9+=,.@_-]{1,64}$", var.initial.administrator_arn))
      ) &&
      !can(regex("(?i)^(gptclaw-(dev|foundation|tailscale)|deploy-|build-|publish-|read-)",
        startswith(var.initial.administrator_arn, "arn:aws:sts::") ? split("/", var.initial.administrator_arn)[1] : basename(var.initial.administrator_arn)
      ))
    )
    error_message = "Specify one AWS account and region, HCP organization and independent IAM user or assumed administrator role session in that account."
  }
}

locals {
  workspace = "gptclaw-foundation-${var.initial.account_id}"
  issuer    = "arn:aws:iam::${var.initial.account_id}:oidc-provider/app.terraform.io"
  audience  = "aws.workload.identity"
}

data "aws_caller_identity" "operator" {}
data "aws_iam_openid_connect_provider" "hcp" {
  arn = local.issuer
}

resource "terraform_data" "admission" {
  input = local.workspace
  lifecycle {
    prevent_destroy = true
    # Only offline mock tests omit the workflow's input file. A workspace or
    # variable set must never override the approved configuration in HCP.
    precondition {
      condition = fileexists("${path.module}/deployment.auto.tfvars.json") ? (
        jsonencode({
          initial              = var.initial
          projects             = var.projects
          manage_github_issuer = var.manage_github_issuer
        }) == jsonencode(jsondecode(file("${path.module}/deployment.auto.tfvars.json")))
      ) : true
      error_message = "Workspace inputs differ from the approved registration request."
    }
    precondition {
      condition = (
        data.aws_caller_identity.operator.account_id == var.initial.account_id &&
        data.aws_caller_identity.operator.arn == var.initial.administrator_arn &&
        contains(data.aws_iam_openid_connect_provider.hcp.client_id_list, local.audience)
      )
      error_message = "Verify the exact approved AWS session, account and existing HCP workload identity audience."
    }
  }
}

# AWS maps CreateBudget and notification changes to ModifyBudget.
# Preserve the budget statement while enabling only reviewed ECR repository ARNs.
locals {
  reads = ["budgets:ViewBudget", "budgets:ListTagsForResource"]
  repositories = [for id, project in var.projects :
    "arn:aws:ecr:${var.initial.region}:${var.initial.account_id}:repository/build/${id}"
    if contains(["ecr", "active"], project.stage)
  ]
  ecr_reads  = ["ecr:DescribeRepositories", "ecr:ListTagsForResource"]
  ecr_writes = ["ecr:CreateRepository", "ecr:TagResource", "ecr:PutImageScanningConfiguration", "ecr:PutImageTagMutability"]
  policies = { for phase, actions in {
    plan  = local.reads
    apply = concat(local.reads, ["budgets:ModifyBudget", "budgets:TagResource"])
    } : phase => jsonencode({
      Version = "2012-10-17"
      Statement = concat([{
        Effect   = "Allow"
        Action   = actions
        Resource = "arn:aws:budgets::${var.initial.account_id}:budget/launch-account"
        }], length(local.repositories) == 0 ? [] : [{
        Effect   = "Allow"
        Action   = concat(local.ecr_reads, phase == "apply" ? local.ecr_writes : [])
        Resource = local.repositories
      }])
    })
  }
}

resource "aws_iam_policy" "boundary" {
  name       = "gptclaw-foundation-boundary"
  policy     = local.policies.apply
  depends_on = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "aws_iam_policy" "phase" {
  for_each   = local.policies
  name       = "gptclaw-foundation-${each.key}"
  policy     = each.value
  depends_on = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

resource "aws_iam_role" "phase" {
  for_each             = local.policies
  name                 = "gptclaw-foundation-${each.key}"
  permissions_boundary = aws_iam_policy.boundary.arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.issuer }
      Condition = { StringEquals = {
        "app.terraform.io:aud" = local.audience
        "app.terraform.io:sub" = "organization:${var.initial.organization}:project:${local.workspace}:workspace:${local.workspace}:run_phase:${each.key}"
      } }
    }]
  })
  lifecycle { prevent_destroy = true }
}

resource "aws_iam_role_policy_attachment" "phase" {
  for_each   = local.policies
  role       = aws_iam_role.phase[each.key].name
  policy_arn = aws_iam_policy.phase[each.key].arn
  lifecycle { prevent_destroy = true }
}

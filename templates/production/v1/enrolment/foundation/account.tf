# Continue the existing account state without provisioning an application.
terraform {
  required_version = "= 1.16.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.68.0"
    }
  }
}

variable "account" {
  type = object({
    account_id  = string
    region      = string
    budget_usd  = number
    alert_email = string
  })
  nullable = false

  validation {
    condition = (
      can(regex("^[0-9]{12}$", var.account.account_id)) &&
      can(regex("^[a-z]{2}-[a-z]+-[0-9]+$", var.account.region)) &&
      var.account.budget_usd > 0 && floor(var.account.budget_usd) == var.account.budget_usd &&
      can(regex("^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$", var.account.alert_email))
    )
    error_message = "Specify the AWS account and region, a positive whole-dollar monthly budget and the approved email recipient."
  }
}

provider "aws" {
  region              = var.account.region
  allowed_account_ids = [var.account.account_id]
  default_tags {
    tags = { ManagedBy = "Terraform", Scope = "foundation" }
  }
}

data "aws_caller_identity" "plan" {}

resource "terraform_data" "admission" {
  input = [for id in sort(tolist(var.projects)) : id]
  lifecycle {
    prevent_destroy = true
    # Only offline mock tests omit the workflow's input file. A workspace or
    # variable set must never override the approved configuration in HCP.
    precondition {
      condition = fileexists("${path.module}/deployment.auto.tfvars.json") ? (
        jsonencode({ account = var.account, projects = sort(tolist(var.projects)) }) == jsonencode(jsondecode(file("${path.module}/deployment.auto.tfvars.json")))
      ) : true
      error_message = "Workspace inputs differ from the approved registration request."
    }
    precondition {
      condition = (
        data.aws_caller_identity.plan.account_id == var.account.account_id &&
        can(regex("^arn:aws:sts::${var.account.account_id}:assumed-role/gptclaw-foundation-plan/[^/]+$", data.aws_caller_identity.plan.arn))
      )
      error_message = "The foundation plan must use its dedicated AWS plan role."
    }
  }
}

resource "aws_budgets_budget" "limit" {
  for_each     = { account = var.account.budget_usd }
  name         = "launch-${each.key}"
  budget_type  = "COST"
  limit_unit   = "USD"
  limit_amount = tostring(each.value)
  time_unit    = "MONTHLY"
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.account.alert_email]
  }
  depends_on = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

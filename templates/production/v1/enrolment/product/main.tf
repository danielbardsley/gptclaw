terraform {
  required_version = "= 1.16.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.68.0"
    }
  }
}

provider "aws" {
  region              = var.registration.region
  allowed_account_ids = [var.registration.account_id]
  default_tags {
    tags = {
      Project     = var.registration.project
      Environment = var.registration.environment
      Workload    = "${var.registration.project}-${var.registration.environment}"
      ManagedBy   = "Terraform"
    }
  }
}

variable "registration" {
  type = object({
    project             = string
    environment         = string
    account_id          = string
    region              = string
    organization        = string
    workspace_id        = string
    registration_sha256 = string
    revision            = string
    marker              = string
  })
  nullable = false
  validation {
    condition = (
      can(regex("^[a-z][a-z0-9]{2,11}$", var.registration.project)) &&
      var.registration.environment == "production" &&
      can(regex("^[0-9]{12}$", var.registration.account_id)) &&
      can(regex("^[a-z]{2}-[a-z]+-[0-9]+$", var.registration.region)) &&
      can(regex("^[0-9a-f]{64}$", var.registration.registration_sha256)) &&
      can(regex("^[A-Za-z0-9_-]+$", var.registration.organization)) &&
      can(regex("^([a-f0-9]{40})?$", var.registration.revision))
    )
    error_message = "Require one reviewed production registration and optional revision."
  }
}

variable "TFC_WORKSPACE_ID" { type = string }
variable "TFC_WORKSPACE_SLUG" { type = string }
variable "TFC_PROJECT_NAME" { type = string }
variable "TFC_RUN_ID" { type = string }
variable "TFC_CONFIGURATION_VERSION_GIT_BRANCH" { type = string }
variable "TFC_CONFIGURATION_VERSION_GIT_COMMIT_SHA" { type = string }
variable "TFC_CONFIGURATION_VERSION_GIT_TAG" {
  type    = string
  default = ""
}

locals {
  name = "${var.registration.project}-production"
}

resource "terraform_data" "enrolment" {
  input = {
    registration = var.registration.registration_sha256
    marker       = var.registration.marker
  }
  lifecycle {
    prevent_destroy = true
    precondition {
      condition = (
        var.TFC_WORKSPACE_SLUG == "${var.registration.organization}/${local.name}" &&
        var.TFC_PROJECT_NAME == "launch-${var.registration.project}" &&
        can(regex("^ws-[A-Za-z0-9]+$", var.TFC_WORKSPACE_ID)) &&
        can(regex("^run-[A-Za-z0-9]+$", var.TFC_RUN_ID)) &&
        var.TFC_CONFIGURATION_VERSION_GIT_BRANCH == "terraform/production" &&
        can(regex("^[0-9a-f]{40}$", var.TFC_CONFIGURATION_VERSION_GIT_COMMIT_SHA)) &&
        var.TFC_CONFIGURATION_VERSION_GIT_TAG == ""
      )
      error_message = "Require a VCS run from this project's release branch and workspace."
    }
    precondition {
      condition = fileexists("${path.module}/deployment.auto.tfvars.json") ? (
        jsonencode(var.registration) == jsonencode(jsondecode(file("${path.module}/deployment.auto.tfvars.json")).registration)
      ) : true
      error_message = "HCP variables must not change the reviewed registration."
    }
    precondition {
      condition = (
        var.registration.marker == "registered" && var.TFC_WORKSPACE_ID == var.registration.workspace_id
      )
      error_message = "Wrong enrolment phase or workspace identity."
    }
  }
}

data "aws_caller_identity" "plan" {}

resource "aws_cloudwatch_log_group" "tasks" {
  count             = 1
  name              = "/ecs/${local.name}"
  retention_in_days = 30
  tags              = var.registration.revision == "" ? {} : { Revision = var.registration.revision }
  depends_on        = [terraform_data.enrolment]
  lifecycle {
    prevent_destroy = true
    precondition {
      condition = (
        data.aws_caller_identity.plan.account_id == var.registration.account_id &&
        can(regex("^arn:aws:sts::${var.registration.account_id}:assumed-role/deploy-${local.name}-plan/[^/]+$", data.aws_caller_identity.plan.arn))
      )
      error_message = "The plan must use this project's dedicated plan session."
    }
  }
}

output "group_id" {
  value = aws_cloudwatch_log_group.tasks[0].id
}

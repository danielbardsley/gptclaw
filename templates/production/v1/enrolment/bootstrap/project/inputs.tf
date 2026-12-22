terraform {
  required_version = "= 1.16.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.68.0"
    }
    tfe = {
      source  = "hashicorp/tfe"
      version = "= 0.84.0"
    }
  }
}

variable "id" { type = string }
variable "initial" {
  type = object({ account_id = string, region = string, organization = string })
}
variable "project" {
  type = object({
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
  })
}
variable "github_issuer" { type = string }
variable "hcp_issuer" { type = string }
variable "publisher_key" {
  type      = string
  sensitive = true
  ephemeral = true
  nullable  = false
}

locals {
  connected   = var.project.stage != "publisher"
  active      = var.project.stage == "active"
  workspace   = "${var.id}-production"
  hcp_project = "launch-${var.id}"
  account     = "${var.initial.region}:${var.initial.account_id}"
  repository  = "${var.project.github_owner}/${var.project.repository}"
}

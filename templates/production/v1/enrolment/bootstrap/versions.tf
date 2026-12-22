terraform {
  required_version = "= 1.16.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.68.0"
    }
    github = {
      source  = "integrations/github"
      version = "= 6.13.0"
    }
    tfe = {
      source  = "hashicorp/tfe"
      version = "= 0.84.0"
    }
  }
}

# Supply only the temporary Credentials object in the administrative
# workspace. Terraform omits ephemeral values from saved plans and state.
variable "bootstrap_session" {
  description = "Short-lived AWS session supplied directly to the bootstrap provider."
  ephemeral   = true
  sensitive   = true
  nullable    = false
  type = object({
    AccessKeyId     = string
    SecretAccessKey = string
    SessionToken    = string
    Expiration      = string
  })

  validation {
    condition = try(
      can(regex("^ASIA[A-Z0-9]{16}$", var.bootstrap_session.AccessKeyId)) &&
      length(trimspace(var.bootstrap_session.SecretAccessKey)) > 0 &&
      length(trimspace(var.bootstrap_session.SessionToken)) > 0 &&
      timecmp(var.bootstrap_session.Expiration, plantimestamp()) > 0 &&
      timecmp(var.bootstrap_session.Expiration, timeadd(plantimestamp(), "2h")) <= 0,
      false
    )
    error_message = "Use a complete temporary AWS session expiring within the next two hours."
  }
}

provider "aws" {
  access_key          = var.bootstrap_session.AccessKeyId
  secret_key          = var.bootstrap_session.SecretAccessKey
  token               = var.bootstrap_session.SessionToken
  region              = var.initial.region
  allowed_account_ids = [var.initial.account_id]
  default_tags {
    tags = { ManagedBy = "Terraform", Scope = "administration" }
  }
}

provider "tfe" {
  hostname = "app.terraform.io"
}

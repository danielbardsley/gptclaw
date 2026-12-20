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
    github = {
      source  = "integrations/github"
      version = "= 6.13.0"
    }
  }
}

provider "aws" {
  region              = var.registry.region
  allowed_account_ids = [var.registry.account_id]
  default_tags {
    tags = { ManagedBy = "Terraform", Scope = "foundation" }
  }
}
provider "github" {
  owner = var.registry.github_owner
}
provider "tfe" {}

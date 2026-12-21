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

provider "aws" {
  region              = var.initial.region
  allowed_account_ids = [var.initial.account_id]
  default_tags {
    tags = { ManagedBy = "Terraform", Scope = "administration" }
  }
}

provider "tfe" {
  hostname = "app.terraform.io"
}

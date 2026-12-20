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

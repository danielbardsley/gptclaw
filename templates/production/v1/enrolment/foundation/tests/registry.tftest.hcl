mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/gptclaw-foundation-plan/example"
    }
  }
}

variables {
  account = {
    account_id  = "111122223333"
    region      = "us-east-1"
    budget_usd  = 250
    alert_email = "owner@example.com"
  }
}
run "enrol" {
  command = apply
  variables { projects = ["bravo"] }
  assert {
    condition = (
      aws_ecr_repository.build["bravo"].name == "build/bravo" &&
      aws_ecr_repository.build["bravo"].image_tag_mutability == "IMMUTABLE" &&
      one(aws_ecr_repository.build["bravo"].image_scanning_configuration).scan_on_push &&
      one(aws_ecr_repository.build["bravo"].encryption_configuration).encryption_type == "AES256" &&
      !aws_ecr_repository.build["bravo"].force_delete
    )
    error_message = "Create only immutable, encrypted repositories with scanning."
  }
}
run "neighbour" {
  command = plan
  variables { projects = ["bravo", "alpha"] }
  assert {
    condition = (
      length(aws_ecr_repository.build) == 2 &&
      join(",", terraform_data.admission.input) == "alpha,bravo" &&
      aws_ecr_repository.build["bravo"].name == "build/bravo" &&
      length(aws_budgets_budget.limit) == 1
    )
    error_message = "Adding a neighbour retains the existing registry and budget."
  }
}
run "reject_invalid" {
  command = plan
  variables { projects = ["bad/project"] }
  expect_failures = [var.projects]
}

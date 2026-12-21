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

run "only_the_shared_budget" {
  command = plan
  assert {
    condition = (
      length(terraform_data.admission.input) == 0 &&
      length(aws_budgets_budget.limit) == 1 &&
      aws_budgets_budget.limit["account"].name == "launch-account" &&
      aws_budgets_budget.limit["account"].limit_amount == "250" &&
      aws_budgets_budget.limit["account"].time_unit == "MONTHLY" &&
      aws_budgets_budget.limit["account"].budget_type == "COST" &&
      aws_budgets_budget.limit["account"].limit_unit == "USD" &&
      one(aws_budgets_budget.limit["account"].notification).threshold == 80 &&
      one(aws_budgets_budget.limit["account"].notification).notification_type == "ACTUAL" &&
      one(one(aws_budgets_budget.limit["account"].notification).subscriber_email_addresses) == "owner@example.com"
    )
    error_message = "Start with an empty project registry and a single account budget and recipient."
  }
}

run "reject_development_identity" {
  command = plan
  override_data {
    target = data.aws_caller_identity.plan
    values = { arn = "arn:aws:sts::111122223333:assumed-role/gptclaw-dev-host/instance" }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_apply_identity_during_plan" {
  command = plan
  override_data {
    target = data.aws_caller_identity.plan
    values = { arn = "arn:aws:sts::111122223333:assumed-role/gptclaw-foundation-apply/example" }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_cross_account_identity" {
  command = plan
  override_data {
    target = data.aws_caller_identity.plan
    values = { account_id = "999988887777" }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_unapproved_threshold" {
  command = plan
  variables { account = merge(var.account, { budget_usd = 0 }) }
  expect_failures = [var.account]
}

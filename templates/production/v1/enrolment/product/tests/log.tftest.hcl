mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/deploy-bravo-production-plan/session"
    }
  }
}

variables {
  TFC_WORKSPACE_ID                         = "ws-example"
  TFC_WORKSPACE_SLUG                       = "Example/bravo-production"
  TFC_PROJECT_NAME                         = "launch-bravo"
  TFC_RUN_ID                               = "run-abc"
  TFC_CONFIGURATION_VERSION_GIT_BRANCH     = "terraform/production"
  TFC_CONFIGURATION_VERSION_GIT_COMMIT_SHA = "dddddddddddddddddddddddddddddddddddddddd"
  registration = {
    project             = "bravo"
    environment         = "production"
    organization        = "Example"
    region              = "us-east-1"
    account_id          = "111122223333"
    workspace_id        = "ws-example"
    registration_sha256 = "1111111111111111111111111111111111111111111111111111111111111111"
    marker              = "registered"
    revision            = ""
  }
}

run "create_group" {
  command = apply
  assert {
    condition = (
      aws_cloudwatch_log_group.tasks[0].name == "/ecs/bravo-production" &&
      aws_cloudwatch_log_group.tasks[0].retention_in_days == 30 &&
      length(aws_cloudwatch_log_group.tasks[0].tags) == 0
    )
    error_message = "The first marker deployment has no revision tag."
  }
}

run "tag_in_place" {
  command = apply
  variables {
    registration = merge(var.registration, { revision = var.TFC_CONFIGURATION_VERSION_GIT_COMMIT_SHA })
  }
  assert {
    condition = (
      aws_cloudwatch_log_group.tasks[0].id == run.create_group.group_id &&
      aws_cloudwatch_log_group.tasks[0].tags["Revision"] == var.TFC_CONFIGURATION_VERSION_GIT_COMMIT_SHA
    )
    error_message = "A revision may not replace the group."
  }
}

run "refuse_other_role" {
  command = plan
  override_data {
    target = data.aws_caller_identity.plan
    values = { arn = "arn:aws:sts::111122223333:assumed-role/deploy-sibling-production-plan/session" }
  }
  expect_failures = [aws_cloudwatch_log_group.tasks]
}
run "refuse_wrong_release_branch" {
  command = plan
  variables { TFC_CONFIGURATION_VERSION_GIT_BRANCH = "main" }
  expect_failures = [terraform_data.enrolment]
}
run "refuse_other_workspace" {
  command = plan
  variables { TFC_WORKSPACE_ID = "ws-other" }
  expect_failures = [terraform_data.enrolment]
}

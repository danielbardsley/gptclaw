mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/AWSReservedSSO_AdministratorAccess_1234/owner+test@example.com"
    }
  }
  mock_data "aws_iam_openid_connect_provider" {
    defaults = { client_id_list = ["aws.workload.identity"] }
  }
}
mock_provider "tfe" {}

variables {
  bootstrap_session = {
    AccessKeyId     = format("%s%016d", "ASIA", 0)
    SecretAccessKey = "mock"
    SessionToken    = "mock"
    Expiration      = replace(timeadd(timestamp(), "30m"), "Z", "+00:00")
  }
  initial = {
    account_id        = "111122223333"
    organization      = "example"
    region            = "us-east-1"
    administrator_arn = "arn:aws:sts::111122223333:assumed-role/AWSReservedSSO_AdministratorAccess_1234/owner+test@example.com"
  }
}

run "create_budget_only_foundation_trust" {
  command = plan

  override_resource {
    target          = tfe_project.foundation
    override_during = plan
    values          = { id = "prj-FoundationSample" }
  }
  override_resource {
    target          = tfe_workspace.foundation
    override_during = plan
    values          = { id = "ws-FoundationSample" }
  }
  override_resource {
    target          = aws_iam_policy.boundary
    override_during = plan
    values          = { arn = "arn:aws:iam::111122223333:policy/gptclaw-foundation-boundary" }
  }
  override_resource {
    target          = aws_iam_policy.phase["plan"]
    override_during = plan
    values          = { arn = "arn:aws:iam::111122223333:policy/gptclaw-foundation-plan" }
  }
  override_resource {
    target          = aws_iam_policy.phase["apply"]
    override_during = plan
    values          = { arn = "arn:aws:iam::111122223333:policy/gptclaw-foundation-apply" }
  }
  override_resource {
    target          = aws_iam_role.phase["plan"]
    override_during = plan
    values          = { arn = "arn:aws:iam::111122223333:role/gptclaw-foundation-plan" }
  }
  override_resource {
    target          = aws_iam_role.phase["apply"]
    override_during = plan
    values          = { arn = "arn:aws:iam::111122223333:role/gptclaw-foundation-apply" }
  }

  assert {
    condition = (
      tfe_project.foundation.organization == "example" &&
      tfe_project.foundation.name == "gptclaw-foundation-111122223333" &&
      tfe_workspace.foundation.project_id == "prj-FoundationSample" &&
      tfe_workspace.foundation.name == tfe_project.foundation.name &&
      tfe_workspace.foundation.organization == tfe_project.foundation.organization &&
      tfe_workspace.foundation.working_directory == "foundation" &&
      tfe_workspace.foundation.terraform_version == "1.16.5" &&
      !tfe_workspace.foundation.auto_apply && !tfe_workspace.foundation.allow_destroy_plan &&
      !tfe_workspace.foundation.force_delete && !tfe_workspace.foundation.queue_all_runs &&
      length(tfe_workspace.foundation.vcs_repo) == 0 &&
      tfe_workspace_settings.foundation.workspace_id == "ws-FoundationSample" &&
      tfe_workspace_settings.foundation.execution_mode == "remote" &&
      !tfe_workspace_settings.foundation.global_remote_state &&
      !tfe_workspace_settings.foundation.project_remote_state &&
      length(tfe_workspace_settings.foundation.remote_state_consumer_ids) == 0
    )
    error_message = "Use a new dedicated remote workspace with private state and manual applies."
  }

  assert {
    condition = (
      length(tfe_variable.dynamic) == 3 &&
      alltrue([for key, binding in tfe_variable.dynamic :
        binding.workspace_id == "ws-FoundationSample" && binding.category == "env" && binding.key == key
      ]) &&
      tfe_variable.dynamic["TFC_AWS_PROVIDER_AUTH"].value == "true" &&
      toset(keys(aws_iam_role.phase)) == toset(["plan", "apply"]) &&
      alltrue([for phase, role in aws_iam_role.phase :
        role.name == "gptclaw-foundation-${phase}" &&
        tfe_variable.dynamic["TFC_AWS_${upper(phase)}_ROLE_ARN"].value == role.arn &&
        jsondecode(role.assume_role_policy).Statement == [{
          Effect    = "Allow"
          Action    = "sts:AssumeRoleWithWebIdentity"
          Principal = { Federated = "arn:aws:iam::111122223333:oidc-provider/app.terraform.io" }
          Condition = { StringEquals = {
            "app.terraform.io:aud" = "aws.workload.identity"
            "app.terraform.io:sub" = "organization:example:project:gptclaw-foundation-111122223333:workspace:gptclaw-foundation-111122223333:run_phase:${phase}"
          } }
        }]
      ])
    )
    error_message = "Only the corresponding foundation phase can assume each role."
  }

  assert {
    condition = (
      aws_iam_policy.boundary.policy == aws_iam_policy.phase["apply"].policy &&
      alltrue([for phase, role in aws_iam_role.phase :
        role.permissions_boundary == aws_iam_policy.boundary.arn &&
        aws_iam_role_policy_attachment.phase[phase].role == role.name &&
        aws_iam_role_policy_attachment.phase[phase].policy_arn == aws_iam_policy.phase[phase].arn &&
        length(jsondecode(aws_iam_policy.phase[phase].policy).Statement) == 1 &&
        one(jsondecode(aws_iam_policy.phase[phase].policy).Statement).Effect == "Allow" &&
        one(jsondecode(aws_iam_policy.phase[phase].policy).Statement).Resource == "arn:aws:budgets::111122223333:budget/launch-account" &&
        toset(one(jsondecode(aws_iam_policy.phase[phase].policy).Statement).Action) == toset(concat(
          ["budgets:ViewBudget", "budgets:ListTagsForResource"],
          phase == "apply" ? ["budgets:ModifyBudget", "budgets:TagResource"] : []
        ))
      ])
    )
    error_message = "The plan role may only read the account budget. Apply is limited to that budget by its policy and boundary."
  }
}

run "reject_incorrect_audience" {
  command = plan
  override_data {
    target = data.aws_iam_openid_connect_provider.hcp
    values = { client_id_list = ["other"] }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_different_session" {
  command = plan
  override_data {
    target = data.aws_caller_identity.operator
    values = { account_id = "111122223333", arn = "arn:aws:sts::111122223333:assumed-role/AWSReservedSSO_AdministratorAccess_1234/another@example.com" }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_different_account" {
  command = plan
  override_data {
    target = data.aws_caller_identity.operator
    values = { account_id = "444455556666", arn = "arn:aws:sts::111122223333:assumed-role/AWSReservedSSO_AdministratorAccess_1234/owner+test@example.com" }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_root" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:iam::111122223333:root" })
  }
  expect_failures = [var.initial]
}

run "reject_development_role" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:sts::111122223333:assumed-role/gptclaw-dev-host/session" })
  }
  expect_failures = [var.initial]
}

run "reject_self_management" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:sts::111122223333:assumed-role/gptclaw-foundation-apply/session" })
  }
  expect_failures = [var.initial]
}

run "reject_wildcard_session" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:sts::111122223333:assumed-role/administrator/*" })
  }
  expect_failures = [var.initial]
}

run "allow_temporary_administrator_user_session" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:iam::111122223333:user/admins/aws/owner+test@example.com" })
  }
  override_data {
    target = data.aws_caller_identity.operator
    values = { account_id = "111122223333", arn = "arn:aws:iam::111122223333:user/admins/aws/owner+test@example.com" }
  }
}

run "reject_user_mismatch" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:iam::111122223333:user/operator" })
  }
  override_data {
    target = data.aws_caller_identity.operator
    values = { account_id = "111122223333", arn = "arn:aws:iam::111122223333:user/another" }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_deployment_user_in_path" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:iam::111122223333:user/admins/Deploy-example" })
  }
  expect_failures = [var.initial]
}

run "reject_cross_account_user" {
  command = plan
  variables {
    initial = merge(var.initial, { administrator_arn = "arn:aws:iam::444455556666:user/operator" })
  }
  expect_failures = [var.initial]
}

run "reject_permanent_key" {
  command = plan
  variables {
    bootstrap_session = merge(var.bootstrap_session, { AccessKeyId = format("%s%016d", "AKIA", 0) })
  }
  expect_failures = [var.bootstrap_session]
}

run "reject_incomplete_session" {
  command = plan
  variables {
    bootstrap_session = merge(var.bootstrap_session, { SessionToken = "" })
  }
  expect_failures = [var.bootstrap_session]
}

run "reject_expired_session" {
  command = plan
  variables {
    bootstrap_session = merge(var.bootstrap_session, { Expiration = "2020-01-01T00:00:00Z" })
  }
  expect_failures = [var.bootstrap_session]
}

run "reject_excessive_lifetime" {
  command = plan
  variables {
    bootstrap_session = merge(var.bootstrap_session, { Expiration = timeadd(timestamp(), "3h") })
  }
  expect_failures = [var.bootstrap_session]
}

run "reject_invalid_expiry" {
  command = plan
  variables {
    bootstrap_session = merge(var.bootstrap_session, { Expiration = "invalid" })
  }
  expect_failures = [var.bootstrap_session]
}

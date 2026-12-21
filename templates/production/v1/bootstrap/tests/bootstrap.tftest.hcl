mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/administration-plan/test"
    }
  }
  mock_data "aws_iam_openid_connect_provider" {
    defaults = { client_id_list = ["aws.workload.identity"] }
  }
}
mock_provider "github" {
  mock_data "github_repository" {
    defaults = { repo_id = 12345, default_branch = "main", archived = false, fork = false }
  }
  mock_data "github_actions_environment_public_key" {
    defaults = { key_id = "test-key" }
  }
}
mock_provider "tfe" {}

variables {
  management = jsondecode(file("tests/management.json"))
}

run "protect_foundation_before_creating_credentials" {
  command = plan

  override_resource {
    target          = tfe_workspace.foundation
    override_during = plan
    values          = { id = "ws-FoundationSample" }
  }
  override_resource {
    target          = tfe_policy.foundation
    override_during = plan
    values          = { id = "pol-FoundationSample" }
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
      tfe_workspace.foundation.name == "gptclaw-foundation-111122223333" &&
      tfe_workspace.foundation.working_directory == "foundation" &&
      tfe_workspace.foundation.terraform_version == "1.16.5" &&
      !tfe_workspace.foundation.auto_apply && !tfe_workspace.foundation.allow_destroy_plan &&
      length(tfe_workspace.foundation.vcs_repo) == 0 &&
      tfe_workspace_settings.foundation.execution_mode == "remote" &&
      !tfe_workspace_settings.foundation.global_remote_state &&
      !tfe_workspace_settings.foundation.project_remote_state &&
      length(tfe_workspace_settings.foundation.remote_state_consumer_ids) == 0
    )
    error_message = "The foundation requires an independent API-driven workspace with private state and reviewed applies."
  }

  assert {
    condition = (
      tfe_policy.foundation.name == "gptclaw-foundation-v1" &&
      tfe_policy.foundation.kind == "opa" &&
      tfe_policy.foundation.enforce_mode == "mandatory" &&
      tfe_policy.foundation.query == "data.gptclaw.deny" &&
      tfe_policy.foundation.policy == file("../foundation/launch.rego") &&
      tfe_policy_set.foundation.name == "gptclaw-foundation-v1" &&
      tfe_policy_set.foundation.kind == "opa" &&
      !tfe_policy_set.foundation.overridable &&
      tfe_policy_set.foundation.global != true &&
      tfe_policy_set.foundation.policy_ids == toset(["pol-FoundationSample"]) &&
      tfe_policy_set.foundation.workspace_ids == toset(["ws-FoundationSample"])
    )
    error_message = "The foundation must use the independent, mandatory and non-overridable launch policy."
  }

  assert {
    condition = (
      length(tfe_team_access.phase) == 2 &&
      alltrue([for phase, grant in tfe_team_access.phase :
        grant.workspace_id == "ws-FoundationSample" &&
        one(grant.permissions).runs == phase &&
        one(grant.permissions).variables == "none" &&
        one(grant.permissions).state_versions == "none" &&
        !one(grant.permissions).policy_overrides &&
        !tfe_team.phase[phase].allow_member_token_management
      ]) &&
      alltrue([for phase, role in aws_iam_role.phase :
        role.permissions_boundary == var.management.boundary_arn &&
        aws_iam_role_policy_attachment.phase[phase].policy_arn == var.management["${phase}_policy_arn"] &&
        jsondecode(role.assume_role_policy).Statement[0].Principal.Federated == var.management.hcp_issuer_arn &&
        jsondecode(role.assume_role_policy).Statement[0].Condition.StringEquals["app.terraform.io:aud"] == "aws.workload.identity" &&
        jsondecode(role.assume_role_policy).Statement[0].Condition.StringEquals["app.terraform.io:sub"] == "organization:example:project:gptclaw-foundation-111122223333:workspace:gptclaw-foundation-111122223333:run_phase:${phase}" &&
        tfe_variable.dynamic["TFC_AWS_${upper(phase)}_ROLE_ARN"].value == role.arn
      ]) &&
      tfe_variable.dynamic["TFC_AWS_PROVIDER_AUTH"].value == "true"
    )
    error_message = "Use dedicated phase identities with exact trust and no token management, policy overrides or state access."
  }

  assert {
    condition = (
      length(github_repository_environment.gate) == 2 &&
      length(github_actions_environment_variable.contract) == 10 &&
      length(github_actions_environment_secret.phase) == 0 &&
      alltrue([for phase, gate in github_repository_environment.gate :
        gate.repository == var.management.repository &&
        gate.environment == "foundation-${phase}" &&
        gate.prevent_self_review && !gate.can_admins_bypass &&
        toset(one(gate.reviewers).users) == var.management.reviewers &&
        one(gate.deployment_branch_policy).custom_branch_policies &&
        github_repository_environment_deployment_policy.main[phase].branch_pattern == "main" &&
        github_actions_environment_variable.contract["${phase}-HCP_WORKSPACE_ID"].value == "ws-FoundationSample" &&
        github_actions_environment_variable.contract["${phase}-FOUNDATION_ACCOUNT"].value == var.management.account_id
      ])
    )
    error_message = "Both gates require independent reviewers and main-only deployment. Leave credentials unbound during setup."
  }
}

run "reject_self_management" {
  command = plan
  override_data {
    target = data.aws_caller_identity.operator
    values = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/gptclaw-foundation-apply/test"
    }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_incompatible_issuer" {
  command = plan
  override_data {
    target = data.aws_iam_openid_connect_provider.hcp
    values = { client_id_list = ["other"] }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_recreated_repository" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { repository_id = 12346 })
  }
  expect_failures = [terraform_data.admission]
}

run "reject_cross_account_policy" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { boundary_arn = "arn:aws:iam::444455556666:policy/other" })
  }
  expect_failures = [var.management]
}

run "reject_shared_policy" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { apply_policy_arn = "arn:aws:iam::111122223333:policy/approved/foundation-plan" })
  }
  expect_failures = [var.management]
}

run "require_independent_review" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { reviewers = [] })
  }
  expect_failures = [var.management]
}

run "bind_sealed_credentials_to_existing_environments" {
  command = plan
  variables {
    sealed_phase_tokens = { for phase in ["plan", "apply"] :
      phase => { key_id = "test-key", ciphertext = base64encode(join("", [for i in range(20) : phase])) }
    }
  }
  assert {
    condition = (
      length(github_actions_environment_secret.phase) == 2 &&
      alltrue([for phase, binding in github_actions_environment_secret.phase :
        binding.environment == "foundation-${phase}" &&
        binding.secret_name == "HCP_TOKEN" && binding.key_id == "test-key"
      ])
    )
    error_message = "The second pass binds each environment separately."
  }
}

run "reject_stale_environment_key" {
  command = plan
  variables {
    sealed_phase_tokens = { for phase in ["plan", "apply"] :
      phase => { key_id = phase == "apply" ? "stale-key" : "test-key", ciphertext = base64encode(join("", [for i in range(20) : phase])) }
    }
  }
  expect_failures = [github_actions_environment_secret.phase["apply"]]
}

run "reject_partial_credential_binding" {
  command = plan
  variables {
    sealed_phase_tokens = {
      plan = { key_id = "test-key", ciphertext = base64encode(join("", [for i in range(20) : "plan"])) }
    }
  }
  expect_failures = [var.sealed_phase_tokens]
}

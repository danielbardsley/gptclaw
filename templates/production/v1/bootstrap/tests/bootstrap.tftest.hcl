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
    defaults = { repo_id = 12345, visibility = "private", default_branch = "main", archived = false, fork = false }
  }
  mock_data "github_actions_public_key" {
    defaults = { key_id = "repo-key" }
  }
  mock_data "github_actions_environment_public_key" {
    defaults = { key_id = "test-key" }
  }
}
mock_provider "tfe" {}

variables {
  management = jsondecode(file("tests/management.json"))
  public_management = merge(jsondecode(file("tests/management.json")), {
    repository        = "gptclaw"
    repository_id     = 1358399482
    github_owner_id   = 8332832
    operator_id       = 8332832
    reviewers         = []
    public_foundation = true
  })
  # SHA-256 of the complete public management fixture in compact sorted JSON.
  public_sha = "19aaf34af33da7468244fbfe3b328c32c9b7fdea6f6b70f0a9ab0564680d6100"
  repo_tokens = { for phase in ["plan", "apply"] :
    phase => { key_id = "repo-key", ciphertext = base64encode(sha256(phase)) }
  }
  repo_records = { key_id = "repo-key", ciphertext = base64encode(sha256("records")) }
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
      length(github_actions_variable.operator) == 0 &&
      length(github_actions_secret.operator) == 0 &&
      length(github_actions_secret.foundation_records) == 0 &&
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

run "private_owner_foundation" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { reviewers = [], operator_id = 112233, github_owner_id = 112233 })
    sealed_phase_tokens = { for phase in ["plan", "apply"] :
      phase => { key_id = "repo-key", ciphertext = base64encode(join("", [for i in range(20) : phase])) }
    }
  }
  override_resource {
    target          = tfe_workspace.foundation
    override_during = plan
    values          = { id = "ws-FoundationSample" }
  }
  assert {
    condition = (
      length(github_repository_environment.gate) == 0 &&
      length(github_repository_environment_deployment_policy.main) == 0 &&
      length(github_actions_environment_variable.contract) == 0 &&
      length(github_actions_environment_secret.phase) == 0 &&
      length(data.github_actions_environment_public_key.existing) == 0 &&
      length(github_actions_secret.foundation_records) == 0 &&
      { for k, v in github_actions_variable.operator : v.variable_name => v.value } == {
        PROJECT_OWNER_ID            = "112233"
        RELEASE_OPERATOR_ID         = "112233"
        RELEASE_REPOSITORY_ID       = "12345"
        FOUNDATION_HCP_ORG          = "example"
        FOUNDATION_HCP_WORKSPACE    = "gptclaw-foundation-111122223333"
        FOUNDATION_HCP_WORKSPACE_ID = "ws-FoundationSample"
        FOUNDATION_ACCOUNT          = "111122223333"
        FOUNDATION_REGION           = "us-east-1"
      } &&
      length(github_actions_secret.operator) == 2 &&
      alltrue([for phase, binding in github_actions_secret.operator :
        binding.repository == var.management.repository &&
        binding.secret_name == "FOUNDATION_${upper(phase)}_HCP_TOKEN" && binding.key_id == "repo-key"
      ]) &&
      length(tfe_team_access.phase) == 2 && length(aws_iam_role.phase) == 2
    )
    error_message = "Private sole owner uses repository metadata and two phase credentials with separate HCP and AWS permissions."
  }
}

run "reject_public_sole_foundation" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { reviewers = [], operator_id = 112233, github_owner_id = 112233 })
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 12345, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_nonowner_operator" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { reviewers = [], operator_id = 112233, github_owner_id = 445566 })
  }
  expect_failures = [var.management]
}

run "reject_mixed_review_modes" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { operator_id = 112233, github_owner_id = 112233 })
  }
  expect_failures = [var.management]
}

run "reject_stale_repository_key" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { reviewers = [], operator_id = 112233, github_owner_id = 112233 })
    sealed_phase_tokens = { for phase in ["plan", "apply"] :
      phase => { key_id = phase == "apply" ? "stale-key" : "repo-key", ciphertext = base64encode(join("", [for i in range(20) : phase])) }
    }
  }
  expect_failures = [github_actions_secret.operator["apply"]]
}

run "public_gptclaw_bootstrap_without_credentials" {
  command = plan
  variables {
    management        = var.public_management
    bootstrap_request = { phase = "trust", management_sha256 = var.public_sha }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  override_resource {
    target          = tfe_workspace.foundation
    override_during = plan
    values          = { id = "ws-FoundationSample" }
  }
  assert {
    condition = (
      length(github_repository_environment.gate) == 0 &&
      length(github_actions_secret.operator) == 0 &&
      length(github_actions_secret.foundation_records) == 0 &&
      length(data.github_actions_public_key.operator) == 0 &&
      { for k, v in github_actions_variable.operator : v.variable_name => v.value } == {
        PROJECT_OWNER_ID      = "8332832"
        RELEASE_OPERATOR_ID   = "8332832"
        RELEASE_REPOSITORY_ID = "1358399482"
        PUBLIC_FOUNDATION     = "true"
        FOUNDATION_TARGET_SHA = sha256("111122223333\nus-east-1\nexample\ngptclaw-foundation-111122223333\nws-FoundationSample")
      }
    )
    error_message = "Publish only the GptClaw operator IDs, opt-in and target hash, leaving records and credentials unbound."
  }
  assert {
    condition = (
      length([
        terraform_data.admission, tfe_project.foundation, tfe_workspace.foundation,
        tfe_workspace_settings.foundation, tfe_policy.foundation, tfe_policy_set.foundation
      ]) +
      length(aws_iam_role.phase) + length(aws_iam_role_policy_attachment.phase) +
      length(tfe_team.phase) + length(tfe_team_access.phase) + length(tfe_variable.dynamic) +
      length(github_actions_variable.operator) == 22
    )
    error_message = "The initial public trust plan must match the administrative workflow's 22 managed resources."
  }
}

run "bind_records_independently" {
  command = plan
  variables {
    management = var.public_management
    sealed_foundation_records = {
      key_id     = "repo-key"
      ciphertext = base64encode(join("", concat([for i in range(512) : sha256(tostring(i))], [substr(sha256("overhead"), 0, 48)])))
    }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  assert {
    condition = (
      length(github_actions_secret.operator) == 0 &&
      length(github_actions_secret.foundation_records) == 1 &&
      github_actions_secret.foundation_records[0].repository == "gptclaw" &&
      github_actions_secret.foundation_records[0].secret_name == "FOUNDATION_RECORDS" &&
      github_actions_secret.foundation_records[0].key_id == "repo-key" &&
      data.github_actions_public_key.operator[0].repository == "gptclaw"
    )
    error_message = "Seal the foundation records to the GptClaw key independently of both phase credentials."
  }
}

run "reject_stale_records_key" {
  command = plan
  variables {
    management = var.public_management
    sealed_foundation_records = {
      key_id     = "stale-key"
      ciphertext = base64encode(sha256("synthetic"))
    }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [github_actions_secret.foundation_records[0]]
}

run "reject_oversize_records" {
  command = plan
  variables {
    management = var.public_management
    sealed_foundation_records = {
      key_id     = "repo-key"
      ciphertext = base64encode(join("", concat([for i in range(512) : sha256(tostring(i))], [substr(sha256("overhead"), 0, 49)])))
    }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.sealed_foundation_records]
}

run "reject_private_records_binding" {
  command = plan
  variables {
    management = merge(jsondecode(file("tests/management.json")), { reviewers = [], operator_id = 112233, github_owner_id = 112233 })
    sealed_foundation_records = {
      key_id     = "repo-key"
      ciphertext = base64encode(sha256("synthetic"))
    }
  }
  expect_failures = [var.sealed_foundation_records]
}

run "reject_public_profile_for_private_repo" {
  command = plan
  variables {
    management = var.public_management
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "private", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_public_replacement" {
  command = plan
  variables {
    management = merge(var.public_management, { repository_id = 1358399483 })
  }
  expect_failures = [var.management]
}

run "reject_public_rename" {
  command = plan
  variables {
    management = merge(var.public_management, { repository = "other" })
  }
  expect_failures = [var.management]
}

run "reject_public_transfer" {
  command = plan
  variables {
    management = merge(var.public_management, { github_owner_id = 99, operator_id = 99 })
  }
  expect_failures = [var.management]
}

run "reject_public_reviewed_mode" {
  command = plan
  variables {
    management = merge(var.public_management, { operator_id = null, reviewers = [112233] })
  }
  expect_failures = [var.management]
}

run "bootstrap_tokens" {
  command = plan
  variables {
    management          = var.public_management
    bootstrap_request   = { phase = "tokens", management_sha256 = var.public_sha }
    sealed_phase_tokens = var.repo_tokens
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  assert {
    condition     = length(github_actions_secret.operator) == 2 && length(github_actions_secret.foundation_records) == 0
    error_message = "The tokens phase binds both foundation credentials without request records."
  }
}

run "bootstrap_records" {
  command = plan
  variables {
    management                = var.public_management
    bootstrap_request         = { phase = "records", management_sha256 = var.public_sha }
    sealed_phase_tokens       = var.repo_tokens
    sealed_foundation_records = var.repo_records
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  assert {
    condition     = length(github_actions_secret.operator) == 2 && length(github_actions_secret.foundation_records) == 1
    error_message = "The records phase keeps both credential bindings."
  }
}

run "reject_changed_bootstrap_target" {
  command = plan
  variables {
    management        = merge(var.public_management, { region = "us-west-2" })
    bootstrap_request = { phase = "trust", management_sha256 = var.public_sha }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_bootstrap_outside_public_foundation" {
  command = plan
  variables {
    management = merge(var.public_management, { public_foundation = false })
    bootstrap_request = {
      phase             = "trust"
      management_sha256 = sha256(jsonencode(merge(var.public_management, { public_foundation = false })))
    }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "private", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_unknown_phase" {
  command = plan
  variables {
    management        = var.public_management
    bootstrap_request = { phase = "other", management_sha256 = var.public_sha }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_tokens_during_trust" {
  command = plan
  variables {
    management          = var.public_management
    bootstrap_request   = { phase = "trust", management_sha256 = var.public_sha }
    sealed_phase_tokens = var.repo_tokens
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_records_during_trust" {
  command = plan
  variables {
    management                = var.public_management
    bootstrap_request         = { phase = "trust", management_sha256 = var.public_sha }
    sealed_foundation_records = var.repo_records
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_missing_tokens" {
  command = plan
  variables {
    management        = var.public_management
    bootstrap_request = { phase = "tokens", management_sha256 = var.public_sha }
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_premature_records" {
  command = plan
  variables {
    management                = var.public_management
    bootstrap_request         = { phase = "tokens", management_sha256 = var.public_sha }
    sealed_phase_tokens       = var.repo_tokens
    sealed_foundation_records = var.repo_records
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_records_without_tokens" {
  command = plan
  variables {
    management                = var.public_management
    bootstrap_request         = { phase = "records", management_sha256 = var.public_sha }
    sealed_foundation_records = var.repo_records
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_missing_records" {
  command = plan
  variables {
    management          = var.public_management
    bootstrap_request   = { phase = "records", management_sha256 = var.public_sha }
    sealed_phase_tokens = var.repo_tokens
  }
  override_data {
    target = data.github_repository.management
    values = { repo_id = 1358399482, visibility = "public", default_branch = "main", archived = false, fork = false }
  }
  expect_failures = [var.bootstrap_request]
}

run "reject_dev_host_caller" {
  command = plan
  override_data {
    target = data.aws_caller_identity.operator
    values = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/gptclaw-dev-host/test"
    }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_dev_hcp_plan_caller" {
  command = plan
  override_data {
    target = data.aws_caller_identity.operator
    values = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/gptclaw-dev-hcp-plan/test"
    }
  }
  expect_failures = [terraform_data.admission]
}

run "reject_dev_hcp_apply_caller" {
  command = plan
  override_data {
    target = data.aws_caller_identity.operator
    values = {
      account_id = "111122223333"
      arn        = "arn:aws:sts::111122223333:assumed-role/gptclaw-dev-hcp-apply/test"
    }
  }
  expect_failures = [terraform_data.admission]
}

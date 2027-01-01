mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "111122223333"
      arn        = "arn:aws:iam::111122223333:user/operator"
    }
  }
  mock_data "aws_iam_openid_connect_provider" {
    defaults = { client_id_list = ["aws.workload.identity", "sts.amazonaws.com"] }
  }
  mock_resource "aws_iam_openid_connect_provider" {
    defaults = { arn = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com" }
  }
  mock_resource "aws_iam_policy" {
    defaults = { arn = "arn:aws:iam::111122223333:policy/example" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/example" }
  }
  mock_resource "aws_secretsmanager_secret" {
    defaults = {
      id  = "arn:aws:secretsmanager:us-east-1:111122223333:secret:gptclaw/publisher/alpha-ABCDEF"
      arn = "arn:aws:secretsmanager:us-east-1:111122223333:secret:gptclaw/publisher/alpha-ABCDEF"
    }
  }
}
mock_provider "tfe" {
  mock_resource "tfe_project" {
    defaults = { id = "prj-ExampleProject" }
  }
  mock_resource "tfe_workspace" {
    defaults = { id = "ws-ExampleWorkspace" }
  }
}
mock_provider "github" {}

variables {
  bootstrap_session = {
    AccessKeyId     = format("%s%016d", "ASIA", 0)
    SecretAccessKey = "synthetic"
    SessionToken    = "synthetic"
    Expiration      = timeadd(timestamp(), "30m")
  }
  initial = {
    account_id        = "111122223333"
    region            = "us-east-1"
    organization      = "Example"
    administrator_arn = "arn:aws:iam::111122223333:user/operator"
  }
  projects = {
    alpha = {
      repository           = "example"
      github_owner         = "operator"
      owner_id             = 123
      operator_id          = 123
      repository_id        = 456
      publisher_app_id     = 567
      installation_id      = 678
      key_version          = 1
      hcp_installation_id  = "ghain-ExampleInstallation"
      notification_user_id = "user-ExampleOwner"
      subject              = "repo:operator@123/example@456:ref:refs/heads/main"
      publisher_workflow   = "operator/gptclaw/.github/workflows/enrolment-publish.yml@0123456789abcdef0123456789abcdef01234567"
      stage                = "connected"
      registration_sha256  = sha256("registration")
      binding_sha256       = sha256("binding")
    }
  }
}

run "preserve_empty_administration" {
  command = plan
  variables { projects = {} }
  assert {
    condition = (
      terraform_data.admission.input == "gptclaw-foundation-111122223333" &&
      length(module.project) == 0 &&
      length(data.aws_iam_openid_connect_provider.github) == 0 &&
      length(aws_iam_openid_connect_provider.github) == 0 &&
      tfe_workspace.foundation.name == terraform_data.admission.input &&
      !tfe_workspace.foundation.auto_apply && !tfe_workspace.foundation.allow_destroy_plan &&
      tfe_workspace.foundation.working_directory == "foundation" &&
      length(tfe_workspace.foundation.vcs_repo) == 0 &&
      !tfe_workspace_settings.foundation.global_remote_state &&
      !tfe_workspace_settings.foundation.project_remote_state &&
      length(tfe_workspace_settings.foundation.remote_state_consumer_ids) == 0 &&
      length(tfe_variable.dynamic) == 3 &&
      aws_iam_policy.boundary.policy == aws_iam_policy.phase["apply"].policy &&
      alltrue([for role, p in aws_iam_policy.phase :
        one(jsondecode(p.policy).Statement).Resource == "arn:aws:budgets::111122223333:budget/launch-account" &&
        toset(one(jsondecode(p.policy).Statement).Action) == toset(concat(
          ["budgets:ViewBudget", "budgets:ListTagsForResource"],
          role == "apply" ? ["budgets:ModifyBudget", "budgets:TagResource"] : []
        ))
      ])
    )
    error_message = "The baseline retains the budget-only grants, dynamic bindings and private manually applied workspace."
  }
}

run "one_managed_github_issuer_without_project_access" {
  command = plan
  variables {
    projects             = {}
    manage_github_issuer = true
  }
  assert {
    condition = (
      length(module.project) == 0 &&
      length(data.aws_iam_openid_connect_provider.github) == 0 &&
      one(aws_iam_openid_connect_provider.github).url == "https://token.actions.githubusercontent.com" &&
      one(one(aws_iam_openid_connect_provider.github).client_id_list) == "sts.amazonaws.com"
    )
    error_message = "Add just the shared GitHub issuer with the one STS audience."
  }
}

run "only_publisher_bindings_before_connection" {
  command = plan
  variables {
    projects       = { alpha = merge(var.projects.alpha, { stage = "publisher" }) }
    publisher_keys = { alpha = "synthetic" }
  }
  assert {
    condition = (
      length(aws_iam_openid_connect_provider.github) == 0 &&
      length(data.aws_iam_openid_connect_provider.github) == 1 &&
      length(jsondecode(aws_iam_policy.boundary.policy).Statement) == 1 &&
      toset(keys(module.project["alpha"].bindings)) == toset(["PUBLISHER_ROLE_ARN", "PUBLISHER_SECRET_ARN", "ENROLMENT_SHA256"])
    )
    error_message = "Only three non-secret publisher bindings may be delivered before connection."
  }
}

run "keep_inert_when_connected" {
  command = plan
  variables {
    projects = { alpha = merge(var.projects.alpha, { stage = "connected" }) }
  }
  assert {
    condition = (
      length(jsondecode(aws_iam_policy.boundary.policy).Statement) == 1 &&
      length(module.project["alpha"].bindings) == 3
    )
    error_message = "Connection alone cannot activate ECR or application bindings."
  }
}

run "ecr_after_proof_and_neighbour_inert" {
  command = plan
  variables {
    projects = {
      alpha = merge(var.projects.alpha, { stage = "ecr" })
      beta = merge(var.projects.alpha, {
        repository = "neighbour", repository_id = 789, publisher_app_id = 890, installation_id = 901,
        subject    = "repo:operator@123/neighbour@789:ref:refs/heads/main"
      })
    }
  }
  assert {
    condition = (
      length(module.project) == 2 && length(module.project["alpha"].bindings) == 3 &&
      length(module.project["beta"].bindings) == 3 &&
      aws_iam_policy.boundary.policy == aws_iam_policy.phase["apply"].policy &&
      alltrue([for role, p in aws_iam_policy.phase :
        length(jsondecode(p.policy).Statement) == 2 &&
        jsondecode(p.policy).Statement[0].Resource == "arn:aws:budgets::111122223333:budget/launch-account" &&
        one(jsondecode(p.policy).Statement[1].Resource) == "arn:aws:ecr:us-east-1:111122223333:repository/build/alpha" &&
        toset(jsondecode(p.policy).Statement[1].Action) == toset(concat(
          ["ecr:DescribeRepositories", "ecr:ListTagsForResource"],
          role == "apply" ? ["ecr:CreateRepository", "ecr:TagResource", "ecr:PutImageScanningConfiguration", "ecr:PutImageTagMutability"] : []
        ))
      ])
    )
    error_message = "Only the selected repository should be admitted to the existing foundation policy."
  }
}

run "active_bindings_for_the_registered_repository" {
  command = plan
  variables { projects = { alpha = merge(var.projects.alpha, { stage = "active" }) } }
  assert {
    condition = (
      length(module.project["alpha"].bindings) == 16 &&
      module.project["alpha"].bindings.REGISTRY == "111122223333.dkr.ecr.us-east-1.amazonaws.com/build/alpha" &&
      module.project["alpha"].bindings.PRODUCTION_HCP_WORKSPACE == "alpha-production" &&
      module.project["alpha"].bindings.ENROLMENT_BINDING_SHA256 == sha256("binding")
    )
    error_message = "Access and registry bindings must resolve to exactly the approved project."
  }
}

run "reject_subject_from_another_project" {
  command = plan
  variables { projects = { alpha = merge(var.projects.alpha, { subject = "repo:operator/other:ref:refs/heads/main" }) } }
  expect_failures = [var.projects]
}

run "reject_shared_repository" {
  command = plan
  variables {
    projects = {
      alpha = var.projects.alpha
      beta  = merge(var.projects.alpha, { repository = "other", repository_id = 456, publisher_app_id = 777, installation_id = 888, subject = "repo:operator/other:ref:refs/heads/main" })
    }
  }
  expect_failures = [var.projects]
}

run "reject_wrong_issuer" {
  command = plan
  variables { projects = { alpha = merge(var.projects.alpha, { stage = "active" }) } }
  override_data {
    target = data.aws_iam_openid_connect_provider.github[0]
    values = { client_id_list = ["other"] }
  }
  expect_failures = [data.aws_iam_openid_connect_provider.github]
}

run "reject_unpinned_publisher" {
  command = plan
  variables { projects = { alpha = merge(var.projects.alpha, { publisher_workflow = "operator/gptclaw/.github/workflows/enrolment-publish.yml@main" }) } }
  expect_failures = [var.projects]
}

run "reject_empty_publisher_map" {
  command = plan
  variables {
    projects       = { alpha = merge(var.projects.alpha, { stage = "publisher" }) }
    publisher_keys = {}
  }
  expect_failures = [var.publisher_keys]
}

run "reject_blank_publisher_key" {
  command = plan
  variables {
    projects       = { alpha = merge(var.projects.alpha, { stage = "publisher" }) }
    publisher_keys = { alpha = " " }
  }
  expect_failures = [var.publisher_keys]
}

run "reject_key_after_publisher_setup" {
  command = plan
  variables { publisher_keys = { alpha = "synthetic" } }
  expect_failures = [var.publisher_keys]
}

run "reject_reused_app" {
  command = plan
  variables {
    projects = {
      alpha = var.projects.alpha
      beta = merge(var.projects.alpha, {
        repository = "other", repository_id = 777, installation_id = 888,
        subject    = "repo:operator/other:ref:refs/heads/main"
      })
    }
  }
  expect_failures = [var.projects]
}

run "reject_unreviewed_key_rotation" {
  command = plan
  variables { projects = { alpha = merge(var.projects.alpha, { key_version = 2 }) } }
  expect_failures = [var.projects]
}

run "reject_reused_repository_token" {
  command = plan
  variables {
    projects = {
      alpha = merge(var.projects.alpha, { stage = "active" })
      beta = merge(var.projects.alpha, {
        stage   = "active", repository = "neighbour", repository_id = 789, publisher_app_id = 890, installation_id = 901,
        subject = "repo:operator@123/neighbour@789:ref:refs/heads/main"
      })
    }
    github_tokens = { alpha = "synthetic", beta = "synthetic" }
  }
  expect_failures = [var.github_tokens]
}

mock_provider "aws" {
  mock_resource "aws_route53_zone" {
    defaults = { name_servers = ["ns1.example.com", "ns2.example.com"], zone_id = "Z0000000000" }
  }
}
mock_provider "tfe" {}
mock_provider "github" {}

variables {
  registry = jsondecode(file("tests/registry.json"))
}
run "independent_projects" {
  command = plan
  assert {
    condition     = length(tfe_workspace.app) == 2 && length(aws_iam_role.phase) == 4 && length(github_repository_environment.gate) == 6 && length(aws_ecr_repository.build) == 2
    error_message = "Each project needs isolated state, roles, approvals and build repository."
  }
  assert {
    condition     = alltrue([for k, v in tfe_workspace.app : !v.auto_apply && v.name == k && !v.allow_destroy_plan]) && alltrue([for k, v in github_repository_environment.gate : v.prevent_self_review && !v.can_admins_bypass])
    error_message = "Protected gates must survive enrollment."
  }
  assert {
    condition     = jsondecode(aws_iam_role.phase["bravo-staging-apply"].assume_role_policy).Statement[0].Condition.StringEquals["app.terraform.io:sub"] == "organization:example:project:launch-bravo:workspace:bravo-staging:run_phase:apply"
    error_message = "Wrong workload trust."
  }
}
run "separate_boundaries" {
  command = plan
  assert {
    condition     = length(aws_cloudfront_origin_access_control.site) == 1 && aws_cloudfront_origin_access_control.site["bravo-staging"].name == "launch-bravo-staging"
    error_message = "The static origin must be account-managed and scoped."
  }
  assert {
    condition     = alltrue([for name, policy in aws_iam_policy.publish : length(policy.policy) <= 6144 && !strcontains(policy.policy, "iam:") && !strcontains(policy.policy, "GetSecretValue") && !strcontains(policy.policy, name == "alpha-staging" ? "bravo-staging" : "alpha-staging")])
    error_message = "Unscoped deployment or oversized policy."
  }
  assert {
    condition     = alltrue([for name, policy in aws_iam_policy.read : length(policy.policy) <= 6144 && !strcontains(policy.policy, "PutSecretValue") && !strcontains(policy.policy, "GetSecretValue")])
    error_message = "Read role must stay scoped and exclude credentials."
  }
}
run "reject_zone" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "bravo-test", "alpha-test"))
  }
  expect_failures = [terraform_data.admission]
}
run "reject_network" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "10.2.0.0", "10.1.0.0"))
  }
  expect_failures = [terraform_data.admission]
}
run "reject_quota" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "\"vpc\": 4", "\"vpc\": 1"))
  }
  expect_failures = [terraform_data.admission]
}
run "reject_budget" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "3000", "750"))
  }
  expect_failures = [terraform_data.admission]
}
run "reject_retired" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "legacy", "bravo"))
  }
  expect_failures = [var.registry]
}
run "reject_repository" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "\"repository\": \"bravo\"", "\"repository\": \"alpha\""))
  }
  expect_failures = [var.registry]
}
run "sealed_phase_only" {
  command = plan
  variables {
    sealed_phase_tokens = {
      alpha-staging-plan = { key_id = "example", ciphertext = base64encode(join("", [for i in range(10) : "synthetic"])) }
    }
  }
  assert {
    condition     = length(github_actions_environment_secret.phase) == 1 && github_actions_environment_secret.phase["alpha-staging-plan"].environment == "staging-plan" && github_actions_environment_secret.phase["alpha-staging-plan"].repository == "alpha"
    error_message = "A plan binding must never reach another gate."
  }
}

run "workspace_role_names" {
  command = plan
  variables {
    registry = jsondecode(replace(replace(file("tests/registry.json"), "alpha", "deploy"), "bravo", "staging"))
  }
  assert {
    condition = alltrue([for arn in local.runtime_roles["deploy-staging"] :
      !strcontains(arn, "*") && !endswith(arn, "-plan") && !endswith(arn, "-apply")
    ]) && length(local.runtime_roles["deploy-staging"]) == 5 && !contains(local.runtime_roles["deploy-staging"], "arn:aws:iam::000000000000:role/deploy-staging-staging-apply")
    error_message = "A project named deploy must never manage the phase roles for another project named staging."
  }
}

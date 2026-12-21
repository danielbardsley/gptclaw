# Only synthetic allocations. There is no operational domain or account here.
mock_provider "aws" {
  mock_resource "aws_route53_zone" {
    defaults = { name_servers = ["ns1.example.com", "ns2.example.com"], zone_id = "Z0000000000" }
  }
}
mock_provider "github" {
  mock_data "github_actions_public_key" {
    defaults = { key_id = "repo-key" }
  }
  mock_data "github_repository" {
    defaults = {
      repo_id  = 123456789, node_id = "R_Fixture", full_name = "example/alphaapi"
      name     = "alphaapi", visibility = "private"
      archived = false, fork = false, default_branch = "main"
    }
  }
}
mock_provider "tfe" {}

variables {
  database_inputs = {
    alphaapi-staging    = { runtime = sha256("temporary-run"), migrator = sha256("temporary-migration") }
    alphaapi-production = { runtime = sha256("persistent-run"), migrator = sha256("persistent-migration") }
  }
}

run "reserve_independent_api_targets" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = {
        alphaapi = jsondecode(file("tests/enrolled-api.json"))
      }
    })
  }
  assert {
    condition = (
      jsondecode(aws_iam_role.build["alphaapi"].assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:example@112233/alphaapi@123456789:environment:build" &&
      github_branch_protection.main["alphaapi"].enforce_admins &&
      one(github_branch_protection.main["alphaapi"].required_pull_request_reviews).require_last_push_approval &&
      one(github_branch_protection.main["alphaapi"].required_status_checks).strict &&
      !github_branch_protection.main["alphaapi"].allows_force_pushes &&
      length(github_actions_environment_variable.owner) == 5 &&
      length(github_actions_variable.operator) == 0 &&
      length(github_actions_secret.operator) == 0
    )
    error_message = "Use exact OIDC IDs, independent main reviews and mandatory application and release checks."
  }
  assert {
    condition = (
      length(aws_ecr_repository.build) == 1 && length(tfe_workspace.app) == 2 &&
      length(aws_iam_role.phase) == 4 && length(github_repository_environment.gate) == 5 &&
      length(tfe_variable.database) == 2 &&
      alltrue([for p in concat(values(aws_iam_policy.publish), values(aws_iam_policy.read)) : length(p.policy) <= 6144]) &&
      alltrue([for k, w in tfe_workspace_settings.app : !w.global_remote_state && !w.project_remote_state]) &&
      local.registration["alphaapi-staging"].zone_name != local.registration["alphaapi-production"].zone_name &&
      local.registration["alphaapi-staging"].cidr != local.registration["alphaapi-production"].cidr
    )
    error_message = "Share the immutable build registry only. Allocate separate state, identities, secrets, DNS and address space."
  }
}

run "neighbor_preserves_existing_api_scope" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = {
        alphaapi = jsondecode(file("tests/enrolled-api.json"))
        bravo    = jsondecode(file("tests/registry.json")).projects.bravo
      }
    })
  }
  assert {
    condition = (
      length(aws_ecr_repository.build) == 2 && length(tfe_workspace.app) == 3 &&
      alltrue([for env in ["alphaapi-production", "alphaapi-staging"] :
        local.registration[env].zone_name == run.reserve_independent_api_targets.registrations[env].zone_name &&
        local.registration[env].cidr == run.reserve_independent_api_targets.registrations[env].cidr &&
        !strcontains(aws_iam_policy.publish[env].policy, "bravo")
      ]) && !strcontains(aws_iam_policy.publish["bravo-staging"].policy, "alphaapi")
    )
    error_message = "Adding a second project must preserve both DogStats targets and confine publish grants."
  }
}

run "reject_reused_repository_name" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = {
        alphaapi = jsondecode(file("tests/enrolled-api.json"))
      }
    })
  }
  override_data {
    target = data.github_repository.project["alphaapi"]
    values = {
      repo_id  = 456789123, node_id = "R_Replaced", full_name = "example/alphaapi"
      archived = false, fork = false, default_branch = "main"
    }
  }
  expect_failures = [data.github_repository.project["alphaapi"]]
}

run "sole_owner_and_reviewed_neighbor" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = {
        alphaapi = {
          repository      = "alphaapi"
          environments    = jsondecode(file("tests/enrolled-api.json")).environments
          operator_id     = 112233
          github_identity = { owner_id = 112233, repository_id = 123456789 }
        }
        bravo = jsondecode(file("tests/registry.json")).projects.bravo
      }
    })
    sealed_phase_tokens = { for phase in ["alphaapi-staging-plan", "alphaapi-staging-apply", "alphaapi-production-plan", "alphaapi-production-apply", "bravo-staging-plan"] :
      phase => { key_id = startswith(phase, "alphaapi-") ? "repo-key" : "environment-key", ciphertext = base64encode(join("", [for i in range(4) : phase])) }
    }
  }
  override_resource {
    target          = tfe_workspace.app["alphaapi-staging"]
    override_during = plan
    values          = { id = "ws-StagingSample123" }
  }
  override_resource {
    target          = tfe_workspace.app["alphaapi-production"]
    override_during = plan
    values          = { id = "ws-ProductionSample" }
  }
  assert {
    condition = (
      length(github_branch_protection.main) == 0 &&
      length(github_actions_environment_variable.owner) == 0 &&
      length(github_repository_environment.gate) == 3 &&
      alltrue([for k, gate in github_repository_environment.gate :
        gate.repository == "bravo" && gate.prevent_self_review && !gate.can_admins_bypass &&
        github_repository_environment_deployment_policy.main[k].branch_pattern == "main"
      ]) &&
      length(github_actions_environment_secret.phase) == 1 &&
      github_actions_environment_secret.phase["bravo-staging-plan"].secret_name == "HCP_TOKEN" &&
      jsondecode(aws_iam_role.build["bravo"].assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:example/bravo:environment:build" &&
      jsondecode(aws_iam_role.build["alphaapi"].assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:example@112233/alphaapi@123456789:ref:refs/heads/main"
    )
    error_message = "Only the private owner project uses main-ref trust without GitHub environments. Preserve the neighbor's independent review gates."
  }
  assert {
    condition = (
      alltrue([for k, v in github_actions_variable.operator : v.repository == "alphaapi" && k == "alphaapi-${v.variable_name}"]) &&
      length(github_actions_variable.operator) == 14 &&
      github_actions_variable.operator["alphaapi-RELEASE_OPERATOR_ID"].value == "112233" &&
      github_actions_variable.operator["alphaapi-PROJECT_OWNER_ID"].value == "112233" &&
      github_actions_variable.operator["alphaapi-RELEASE_REPOSITORY_ID"].value == "123456789" &&
      github_actions_variable.operator["alphaapi-AWS_REGION"].value == "us-east-1" &&
      contains(keys(github_actions_variable.operator), "alphaapi-REGISTRY") &&
      contains(keys(github_actions_variable.operator), "alphaapi-BUILD_ROLE") &&
      alltrue([for env in ["staging", "production"] :
        github_actions_variable.operator["alphaapi-${upper(env)}_HCP_ORG"].value == "example" &&
        github_actions_variable.operator["alphaapi-${upper(env)}_HCP_WORKSPACE"].value == "alphaapi-${env}" &&
        github_actions_variable.operator["alphaapi-${upper(env)}_HCP_WORKSPACE_ID"].value == (env == "production" ? "ws-ProductionSample" : "ws-StagingSample123") &&
        contains(keys(github_actions_variable.operator), "alphaapi-${upper(env)}_REGISTRATION_SHA")
      ])
    )
    error_message = "Publish pinned IDs, build metadata and separate registration and HCP workspace settings for each target."
  }
  assert {
    condition = (
      length(data.github_actions_public_key.operator) == 1 &&
      data.github_actions_public_key.operator["alphaapi"].repository == "alphaapi" &&
      length(github_actions_secret.operator) == 4 &&
      alltrue([for k, binding in github_actions_secret.operator :
        binding.repository == "alphaapi" && binding.key_id == "repo-key" &&
        binding.secret_name == "${upper(replace(trimprefix(k, "alphaapi-"), "-", "_"))}_HCP_TOKEN"
      ])
    )
    error_message = "Only bind sealed, environment- and phase-specific credentials to the approved private repository."
  }
}

run "reject_public_operator_repository" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = {
        repository      = "alphaapi"
        environments    = jsondecode(file("tests/enrolled-api.json")).environments
        operator_id     = 112233
        github_identity = { owner_id = 112233, repository_id = 123456789 }
      } }
    })
  }
  override_data {
    target = data.github_repository.project["alphaapi"]
    values = {
      repo_id = 123456789, node_id = "R_Fixture", full_name = "example/alphaapi"
      name    = "alphaapi", visibility = "public", archived = false, fork = false, default_branch = "main"
    }
  }
  expect_failures = [data.github_repository.project["alphaapi"]]
}

run "reject_wrong_repository_key" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = {
        repository      = "alphaapi"
        environments    = jsondecode(file("tests/enrolled-api.json")).environments
        operator_id     = 112233
        github_identity = { owner_id = 112233, repository_id = 123456789 }
      } }
    })
    sealed_phase_tokens = {
      alphaapi-production-plan = { key_id = "wrong-key", ciphertext = base64encode(join("", [for i in range(20) : "plan"])) }
    }
  }
  expect_failures = [github_actions_secret.operator["alphaapi-production-plan"]]
}

run "reject_mixed_approvals" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = merge(jsondecode(file("tests/enrolled-api.json")), {
        operator_id = 112233, github_identity = { owner_id = 112233, repository_id = 123456789 }
      }) }
    })
  }
  expect_failures = [var.registry]
}

run "reject_sole_checks" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = merge(jsondecode(file("tests/enrolled-api.json")), {
        reviewers = [], operator_id = 112233
      }) }
    })
  }
  expect_failures = [var.registry]
}

run "reject_unpinned_operator" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = merge(jsondecode(file("tests/enrolled-api.json")), {
        reviewers = [], operator_id = 112233, github_identity = null
      }) }
    })
  }
  expect_failures = [var.registry]
}

run "reject_nonowner_operator" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = merge(jsondecode(file("tests/enrolled-api.json")), {
        reviewers = [], operator_id = 556677, github_identity = { owner_id = 112233, repository_id = 123456789 }
      }) }
    })
  }
  expect_failures = [var.registry]
}

run "reject_fractional_operator" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = merge(jsondecode(file("tests/enrolled-api.json")), {
        reviewers = [], operator_id = 112.233, github_identity = { owner_id = 112.233, repository_id = 123456789 }
      }) }
    })
  }
  expect_failures = [var.registry]
}

run "reject_missing_approvals" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = merge(jsondecode(file("tests/enrolled-api.json")), {
        reviewers = []
      }) }
    })
  }
  expect_failures = [var.registry]
}

run "reject_sole_static_enrollment" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = { alphaapi = {
        repository      = "alphaapi"
        environments    = jsondecode(file("tests/registry.json")).projects.bravo.environments
        operator_id     = 112233
        github_identity = { owner_id = 112233, repository_id = 123456789 }
      } }
    })
  }
  expect_failures = [var.registry]
}

# Only synthetic allocations. There is no operational domain or account here.
mock_provider "aws" {
  mock_resource "aws_route53_zone" {
    defaults = { name_servers = ["ns1.example.com", "ns2.example.com"], zone_id = "Z0000000000" }
  }
}
mock_provider "github" {}
mock_provider "tfe" {}

variables {
  database_inputs = {
    dogstats-staging    = { runtime = sha256("temporary-run"), migrator = sha256("temporary-migration") }
    dogstats-production = { runtime = sha256("persistent-run"), migrator = sha256("persistent-migration") }
  }
}

run "reserve_independent_api_targets" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = {
        dogstats = jsondecode(file("tests/enrolled-api.json"))
      }
    })
  }
  assert {
    condition = (
      length(aws_ecr_repository.build) == 1 && length(tfe_workspace.app) == 2 &&
      length(aws_iam_role.phase) == 4 && length(github_repository_environment.gate) == 5 &&
      length(tfe_variable.database) == 2 &&
      alltrue([for k, w in tfe_workspace_settings.app : !w.global_remote_state && !w.project_remote_state]) &&
      local.registration["dogstats-staging"].zone_name != local.registration["dogstats-production"].zone_name &&
      local.registration["dogstats-staging"].cidr != local.registration["dogstats-production"].cidr
    )
    error_message = "Share the immutable build registry only. Allocate separate state, identities, secrets, DNS and address space."
  }
}

run "neighbor_preserves_existing_api_scope" {
  command = plan
  variables {
    registry = merge(jsondecode(file("tests/registry.json")), {
      projects = {
        dogstats = jsondecode(file("tests/enrolled-api.json"))
        bravo    = jsondecode(file("tests/registry.json")).projects.bravo
      }
    })
  }
  assert {
    condition = (
      length(aws_ecr_repository.build) == 2 && length(tfe_workspace.app) == 3 &&
      alltrue([for env in ["dogstats-production", "dogstats-staging"] :
        local.registration[env].zone_name == run.reserve_independent_api_targets.registrations[env].zone_name &&
        local.registration[env].cidr == run.reserve_independent_api_targets.registrations[env].cidr &&
        !strcontains(aws_iam_policy.publish[env].policy, "bravo")
      ]) && !strcontains(aws_iam_policy.publish["bravo-staging"].policy, "dogstats")
    )
    error_message = "Adding a second project must preserve both DogStats targets and confine publish grants."
  }
}

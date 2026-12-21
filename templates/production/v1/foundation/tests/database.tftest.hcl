mock_provider "aws" {
  mock_resource "aws_route53_zone" {
    defaults = { name_servers = ["ns1.example.com", "ns2.example.com"], zone_id = "Z0000000000" }
  }
}
mock_provider "github" {}
mock_provider "tfe" {}

# Two independent applications. Only the receipt pilot has a user map.
variables {
  registry = merge(jsondecode(file("tests/registry.json")), {
    projects = {
      alpha = {
        repository = "alpha"
        reviewers  = [10000]
        environments = {
          production = merge(jsondecode(file("tests/registry.json")).projects.alpha.environments.staging, {
            domain            = "alpha-api"
            database_profile  = "application"
            secret_generation = 3
          })
        }
      }
      bravo = {
        repository = "bravo"
        reviewers  = [10001]
        environments = {
          staging = merge(jsondecode(file("tests/registry.json")).projects.bravo.environments.staging, {
            static            = false
            secret_generation = 1
          })
        }
      }
    }
  })
}

run "application_and_pilot_share_only_the_foundation" {
  command = plan
  variables {
    database_inputs = {
      alpha-production = { runtime = sha256("fixture-runtime"), migrator = sha256("fixture-migration") }
      bravo-staging    = { runtime = sha256("fixture-b-runtime"), migrator = sha256("fixture-b-migration"), users = "synthetic" }
    }
  }
  override_resource {
    target          = tfe_workspace.app["alpha-production"]
    override_during = plan
    values          = { id = "ws-AlphaProdExample" }
  }
  override_resource {
    target          = tfe_workspace.app["bravo-staging"]
    override_during = plan
    values          = { id = "ws-BravoStagingTest" }
  }
  assert {
    condition = (
      length(tfe_workspace.app) == 2 &&
      length(tfe_variable.database) == 2 &&
      toset(local.database_fields["alpha-production"]) == toset(["runtime", "migrator"]) &&
      toset(local.database_fields["bravo-staging"]) == toset(["runtime", "migrator", "users"]) &&
      tfe_variable.database["alpha-production"].workspace_id == "ws-AlphaProdExample" &&
      tfe_variable.database["alpha-production"].value_wo_version == 3 &&
      tfe_variable.database["bravo-staging"].workspace_id == "ws-BravoStagingTest" &&
      tfe_variable.database["bravo-staging"].value_wo_version == 1 &&
      alltrue([for b in tfe_variable.database : b.sensitive && b.key == "TF_VAR_secrets" && b.category == "env"])
    )
    error_message = "A production API needs its own sensitive write-only binding and no permanent staging target. Keep its neighbor independent."
  }
}

run "reject_pilot_users_in_application" {
  command = plan
  variables {
    database_inputs = {
      alpha-production = { runtime = sha256("fixture-runtime"), migrator = sha256("fixture-migration"), users = "synthetic" }
      bravo-staging    = { runtime = sha256("fixture-b-runtime"), migrator = sha256("fixture-b-migration"), users = "synthetic" }
    }
  }
  expect_failures = [tfe_variable.database["alpha-production"]]
}

run "require_pilot_directory" {
  command = plan
  variables {
    database_inputs = {
      alpha-production = { runtime = sha256("fixture-runtime"), migrator = sha256("fixture-migration") }
      bravo-staging    = { runtime = sha256("fixture-b-runtime"), migrator = sha256("fixture-b-migration") }
    }
  }
  expect_failures = [tfe_variable.database["bravo-staging"]]
}

run "reject_shared_runtime_migration_login" {
  command = plan
  variables {
    database_inputs = {
      alpha-production = { runtime = sha256("same-fixture"), migrator = sha256("same-fixture") }
      bravo-staging    = { runtime = sha256("fixture-b-runtime"), migrator = sha256("fixture-b-migration"), users = "synthetic" }
    }
  }
  expect_failures = [tfe_variable.database["alpha-production"]]
}

run "reject_application_without_database" {
  command = plan
  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "\"domain\": \"alpha-test\"", "\"domain\": \"alpha-test\", \"database_profile\": \"application\""))
  }
  expect_failures = [var.registry]
}

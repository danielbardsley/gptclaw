mock_provider "aws" {
  mock_resource "aws_route53_zone" {
    defaults = { name_servers = ["ns1.example.com", "ns2.example.com"], zone_id = "Z0000000000" }
  }
}
mock_provider "github" {}
mock_provider "tfe" {}

variables {
  registry = jsondecode(file("tests/registry.json"))
}

run "mandatory_launch_policy" {
  command = plan

  override_resource {
    target          = tfe_policy.launch
    override_during = plan
    values          = { id = "pol-LaunchPolicyTest" }
  }
  override_resource {
    target          = tfe_workspace.app["alpha-staging"]
    override_during = plan
    values          = { id = "ws-AlphaStagingTest" }
  }
  override_resource {
    target          = tfe_workspace.app["bravo-staging"]
    override_during = plan
    values          = { id = "ws-BravoStagingTest" }
  }

  assert {
    condition = (
      tfe_policy.launch.organization == var.registry.organization &&
      tfe_policy.launch.name == "gptclaw-launch-v1" &&
      tfe_policy.launch.kind == "opa" &&
      tfe_policy.launch.enforce_mode == "mandatory" &&
      tfe_policy.launch.query == "data.gptclaw.deny" &&
      tfe_policy.launch.policy == file("launch.rego")
    )
    error_message = "The mandatory product gate must evaluate the reviewed launch policy and query."
  }

  assert {
    condition = (
      tfe_policy_set.launch.organization == var.registry.organization &&
      tfe_policy_set.launch.name == "gptclaw-launch-v1" &&
      tfe_policy_set.launch.kind == "opa" &&
      !tfe_policy_set.launch.overridable &&
      tfe_policy_set.launch.global != true &&
      tfe_policy_set.launch.policy_ids == toset(["pol-LaunchPolicyTest"]) &&
      tfe_policy_set.launch.workspace_ids == toset(["ws-AlphaStagingTest", "ws-BravoStagingTest"])
    )
    error_message = "The launch set must cover both product workspaces only, without overrides."
  }
}

run "enroll_production_only" {
  command = plan

  variables {
    registry = jsondecode(replace(file("tests/registry.json"), "\"staging\":", "\"production\":"))
  }

  override_resource {
    target          = tfe_workspace.app["alpha-production"]
    override_during = plan
    values          = { id = "ws-AlphaProdExample" }
  }
  override_resource {
    target          = tfe_workspace.app["bravo-production"]
    override_during = plan
    values          = { id = "ws-BravoProdExample" }
  }

  assert {
    condition = (
      tfe_policy_set.launch.workspace_ids == toset(["ws-AlphaProdExample", "ws-BravoProdExample"]) &&
      alltrue([for access in tfe_team_access.phase : !one(access.permissions).policy_overrides])
    )
    error_message = "The policy must follow production enrollment without granting a team an override."
  }
}

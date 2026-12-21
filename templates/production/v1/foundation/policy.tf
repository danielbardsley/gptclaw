# The management workspace has its own independently administered guard.
# This set is authoritative only for the enrolled product workspaces.
resource "tfe_policy" "launch" {
  organization = var.registry.organization
  name         = "gptclaw-launch-v1"
  kind         = "opa"
  enforce_mode = "mandatory"
  query        = "data.gptclaw.deny"
  policy       = file("${path.module}/launch.rego")

  lifecycle {
    prevent_destroy = true
  }
}

resource "tfe_policy_set" "launch" {
  organization = var.registry.organization
  name         = "gptclaw-launch-v1"
  kind         = "opa"
  overridable  = false
  policy_ids   = [tfe_policy.launch.id]

  # The provider prohibits specifying global alongside workspace_ids.
  # HCP selects the supported OPA version at policy-set creation.
  workspace_ids = [for workspace in tfe_workspace.app : workspace.id]

  lifecycle {
    prevent_destroy = true
  }
}

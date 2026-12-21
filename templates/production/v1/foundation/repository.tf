# New enrollments must pin the GitHub subject format actually issued.
# Retain the existing name-only form only for explicitly legacy repositories.
locals {
  pinned_projects = { for k, p in var.registry.projects : k => p if p.github_identity != null }
  sole_projects   = { for k, p in local.pinned_projects : k => p if p.operator_id != null }
  subject_repository = { for k, p in var.registry.projects : k => (
    p.github_identity == null ? "${var.registry.github_owner}/${p.repository}" :
    "${var.registry.github_owner}@${p.github_identity.owner_id}/${p.repository}@${p.github_identity.repository_id}"
  ) }
}

data "github_repository" "project" {
  for_each  = local.pinned_projects
  full_name = "${var.registry.github_owner}/${each.value.repository}"

  lifecycle {
    postcondition {
      condition = (
        self.repo_id == each.value.github_identity.repository_id &&
        self.full_name == "${var.registry.github_owner}/${each.value.repository}" &&
        self.default_branch == "main" && !self.archived && !self.fork &&
        (each.value.operator_id == null || self.visibility == "private")
      )
      error_message = "Reconcile the registered project with its GitHub repository ID, owner and default branch. A sole operator requires a private repository."
    }
  }
}

resource "github_branch_protection" "main" {
  for_each = { for k, p in local.pinned_projects : k => p
    if p.operator_id == null && length(p.github_identity.required_checks) > 0
  }
  repository_id                   = data.github_repository.project[each.key].node_id
  pattern                         = "main"
  enforce_admins                  = true
  allows_deletions                = false
  allows_force_pushes             = false
  require_conversation_resolution = true
  required_status_checks {
    strict   = true
    contexts = sort(tolist(each.value.github_identity.required_checks))
  }
  required_pull_request_reviews {
    required_approving_review_count = 1
    dismiss_stale_reviews           = true
    require_last_push_approval      = true
  }
  lifecycle { prevent_destroy = true }
}

resource "github_actions_environment_variable" "owner" {
  for_each      = { for key, gate in local.gates : key => gate if contains(keys(local.pinned_projects), gate.project) }
  repository    = each.value.repository
  environment   = github_repository_environment.gate[each.key].environment
  variable_name = "PROJECT_OWNER_ID"
  value         = tostring(local.pinned_projects[each.value.project].github_identity.owner_id)
  depends_on    = [github_branch_protection.main]
}

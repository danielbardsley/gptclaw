terraform {
  required_version = "= 1.16.5"
  required_providers {
    github = {
      source  = "integrations/github"
      version = "= 6.13.0"
    }
  }
}

variable "project" {
  type = object({
    github_owner  = string
    repository    = string
    repository_id = number
  })
}

variable "bindings" {
  type = map(string)
}

data "github_repository" "product" {
  full_name = "${var.project.github_owner}/${var.project.repository}"
  lifecycle {
    postcondition {
      condition = (
        self.repo_id == var.project.repository_id &&
        self.full_name == "${var.project.github_owner}/${var.project.repository}" &&
        self.name == var.project.repository && self.default_branch == "main" &&
        self.visibility == "private" && !self.archived && !self.fork
      )
      error_message = "Verify the original private repository, immutable ID, owner, name and main branch."
    }
  }
}

resource "github_actions_variable" "registration" {
  for_each      = var.bindings
  repository    = data.github_repository.product.name
  variable_name = each.key
  value         = each.value
  lifecycle { prevent_destroy = true }
}

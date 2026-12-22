mock_provider "github" {
  mock_data "github_repository" {
    defaults = {
      repo_id        = 1234
      name           = "example"
      full_name      = "operator/example"
      visibility     = "private"
      default_branch = "main"
      archived       = false
      fork           = false
    }
  }
}

variables {
  project = {
    repository    = "example"
    github_owner  = "operator"
    repository_id = 1234
  }
  bindings = {
    ENROLMENT_SHA256 = sha256("example")
  }
}

run "only_bind_selected_private_repository_variables" {
  module { source = "./repository" }
  command = plan
  assert {
    condition = (
      length(github_actions_variable.registration) == 1 &&
      alltrue([for key, v in github_actions_variable.registration :
        v.repository == "example" && v.variable_name == key && v.value == var.bindings[key]
      ])
    )
    error_message = "Only the private registration variable provided by the parent should be configured."
  }
}

run "reject_public_repository" {
  module { source = "./repository" }
  command = plan
  override_data {
    target = data.github_repository.product
    values = { visibility = "public" }
  }
  expect_failures = [data.github_repository.product]
}

run "reject_reused_repository_name" {
  module { source = "./repository" }
  command = plan
  override_data {
    target = data.github_repository.product
    values = { repo_id = 1235 }
  }
  expect_failures = [data.github_repository.product]
}

run "reject_fork" {
  module { source = "./repository" }
  command = plan
  override_data {
    target = data.github_repository.product
    values = { fork = true }
  }
  expect_failures = [data.github_repository.product]
}

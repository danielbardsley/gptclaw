variables {
  TFC_WORKSPACE_ID                         = "ws-example"
  TFC_WORKSPACE_SLUG                       = "Example/bravo-production"
  TFC_PROJECT_NAME                         = "launch-bravo"
  TFC_RUN_ID                               = "run-abc"
  TFC_CONFIGURATION_VERSION_GIT_BRANCH     = "terraform/production"
  TFC_CONFIGURATION_VERSION_GIT_COMMIT_SHA = "dddddddddddddddddddddddddddddddddddddddd"
  registration = {
    project             = "bravo"
    environment         = "production"
    organization        = "Example"
    region              = "us-east-1"
    account_id          = "111122223333"
    workspace_id        = "ws-example"
    registration_sha256 = "1111111111111111111111111111111111111111111111111111111111111111"
    marker              = "registered"
    revision            = ""
  }
}

run "initial_marker" {
  command = plan
  variables {
    registration = merge(var.registration, { workspace_id = "", marker = "provisional" })
  }
  assert {
    condition     = terraform_data.enrolment.input.marker == "provisional"
    error_message = "Create only the built-in provisional marker."
  }
}

run "inert_marker_change" {
  command = plan
  assert {
    condition     = terraform_data.enrolment.input.marker == "registered"
    error_message = "Retain the exact enrolment address."
  }
}

run "refuse_tag" {
  command = plan
  variables { TFC_CONFIGURATION_VERSION_GIT_TAG = "v1" }
  expect_failures = [terraform_data.enrolment]
}

mock_provider "aws" {
  override_during = plan
  mock_resource "aws_iam_policy" {
    defaults = { arn = "arn:aws:iam::111122223333:policy/example" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/example" }
  }
  mock_resource "aws_secretsmanager_secret" {
    defaults = {
      id  = "arn:aws:secretsmanager:us-east-1:111122223333:secret:gptclaw/publisher/alpha-ABCDEF"
      arn = "arn:aws:secretsmanager:us-east-1:111122223333:secret:gptclaw/publisher/alpha-ABCDEF"
    }
  }
}
mock_provider "tfe" {
  override_during = plan
  mock_resource "tfe_project" {
    defaults = { id = "prj-ExampleProject" }
  }
  mock_resource "tfe_workspace" {
    defaults = { id = "ws-ExampleWorkspace" }
  }
}

variables {
  initial = {
    account_id   = "111122223333"
    region       = "us-east-1"
    organization = "Example"
  }
  id            = "alpha"
  publisher_key = ""
  github_issuer = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
  hcp_issuer    = "arn:aws:iam::111122223333:oidc-provider/app.terraform.io"
  project = {
    repository           = "example"
    github_owner         = "operator"
    owner_id             = 123
    operator_id          = 123
    repository_id        = 456
    publisher_app_id     = 567
    installation_id      = 678
    key_version          = 1
    hcp_installation_id  = "ghain-ExampleInstallation"
    notification_user_id = "user-ExampleOwner"
    subject              = "repo:operator@123/example@456:ref:refs/heads/main"
    publisher_workflow   = "operator/gptclaw/.github/workflows/enrolment-publish.yml@0123456789abcdef0123456789abcdef01234567"
    stage                = "connected"
    registration_sha256  = sha256("registration")
    binding_sha256       = sha256("binding")
  }
}

run "publisher_identity_only_before_connection" {
  command = plan
  module { source = "./project" }
  variables {
    project       = merge(var.project, { stage = "publisher" })
    publisher_key = "synthetic"
  }
  assert {
    condition = (
      length(tfe_workspace.product) == 0 &&
      length(aws_iam_role.identity) == 1 &&
      aws_iam_role.identity["publisher"].name == "publish-alpha-production" &&
      aws_secretsmanager_secret.publisher.name == "gptclaw/publisher/alpha" &&
      aws_secretsmanager_secret_version.publisher.secret_string_wo_version == 1 &&
      one(jsondecode(aws_iam_role_policy.grant["publisher"].policy).Statement) == {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = aws_secretsmanager_secret.publisher.arn
      }
    )
    error_message = "The publisher can read only its own App signing key before HCP is connected."
  }
}

run "exact_release_source_and_pinned_job" {
  command = plan
  module { source = "./project" }
  variables { project = merge(var.project, { stage = "active" }) }
  assert {
    condition = (
      aws_iam_role.identity["read"].name == "read-alpha-production" &&
      aws_iam_role.identity["publisher"].assume_role_policy == aws_iam_role.identity["read"].assume_role_policy &&
      one(jsondecode(aws_iam_role.identity["build"].assume_role_policy).Statement).Condition.StringEquals["token.actions.githubusercontent.com:ref"] == "refs/heads/main" &&
      one(jsondecode(aws_iam_role.identity["build"].assume_role_policy).Statement).Condition.StringEquals["token.actions.githubusercontent.com:sub"] == var.project.subject &&
      one(jsondecode(aws_iam_role.identity["read"].assume_role_policy).Statement) == {
        Effect    = "Allow"
        Action    = "sts:AssumeRoleWithWebIdentity"
        Principal = { Federated = var.github_issuer }
        Condition = { StringEquals = {
          "token.actions.githubusercontent.com:aud"                 = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub"                 = "repo:operator@123/example@456:ref:refs/heads/release/production"
          "token.actions.githubusercontent.com:ref"                 = "refs/heads/release/production"
          "token.actions.githubusercontent.com:repository"          = "operator/example"
          "token.actions.githubusercontent.com:repository_id"       = "456"
          "token.actions.githubusercontent.com:repository_owner_id" = "123"
          "token.actions.githubusercontent.com:actor_id"            = "123"
          "token.actions.githubusercontent.com:job_workflow_ref"    = var.project.publisher_workflow
        } }
      }
    )
    error_message = "Use the pinned workflow and source release branch for publication and readback. Keep the build identity on main."
  }
}

run "connected_without_writes" {
  command = plan
  module { source = "./project" }
  variables { project = merge(var.project, { stage = "connected" }) }
  assert {
    condition = (
      toset(keys(aws_iam_role.identity)) == toset(["plan", "apply", "publisher"]) &&
      toset(keys(aws_iam_role_policy.grant)) == toset(["publisher"]) &&
      length(tfe_variable.dynamic) == 3 &&
      tfe_variable.dynamic["TFC_AWS_PROVIDER_AUTH"].value == "true" &&
      alltrue([for phase in ["plan", "apply"] :
        one(jsondecode(aws_iam_policy.boundary[phase].policy).Statement).Effect == "Deny" &&
        aws_iam_role.identity[phase].name == "deploy-alpha-production-${phase}" &&
        one(jsondecode(aws_iam_role.identity[phase].assume_role_policy).Statement) == {
          Effect    = "Allow"
          Action    = "sts:AssumeRoleWithWebIdentity"
          Principal = { Federated = var.hcp_issuer }
          Condition = { StringEquals = {
            "app.terraform.io:aud" = "aws.workload.identity"
            "app.terraform.io:sub" = "organization:Example:project:launch-alpha:workspace:alpha-production:run_phase:${phase}"
          } }
        } &&
        tfe_variable.dynamic["TFC_AWS_${upper(phase)}_ROLE_ARN"].value == aws_iam_role.identity[phase].arn
      ])
    )
    error_message = "Assign only the HCP workspace's dynamic roles without granting the product any AWS permissions."
  }
  assert {
    condition = (
      tfe_project.product[0].name == "launch-alpha" &&
      tfe_workspace.product[0].project_id == tfe_project.product[0].id &&
      tfe_workspace.product[0].name == "alpha-production" &&
      tfe_workspace.product[0].terraform_version == "1.16.5" &&
      tfe_workspace.product[0].working_directory == "product" &&
      tfe_workspace.product[0].auto_apply && tfe_workspace.product[0].file_triggers_enabled &&
      !tfe_workspace.product[0].auto_apply_run_trigger && !tfe_workspace.product[0].speculative_enabled &&
      !tfe_workspace.product[0].allow_destroy_plan && !tfe_workspace.product[0].queue_all_runs &&
      !tfe_workspace.product[0].force_delete &&
      one(tfe_workspace.product[0].vcs_repo).identifier == "operator/example" &&
      one(tfe_workspace.product[0].vcs_repo).branch == "terraform/production" &&
      one(tfe_workspace.product[0].vcs_repo).github_app_installation_id == var.project.hcp_installation_id &&
      tfe_workspace_settings.product[0].execution_mode == "remote" &&
      !tfe_workspace_settings.product[0].global_remote_state &&
      !tfe_workspace_settings.product[0].project_remote_state &&
      length(tfe_workspace_settings.product[0].remote_state_consumer_ids) == 0 &&
      tfe_notification_configuration.owner[0].enabled &&
      tfe_notification_configuration.owner[0].destination_type == "email" &&
      one(tfe_notification_configuration.owner[0].email_user_ids) == var.project.notification_user_id &&
      toset(tfe_notification_configuration.owner[0].triggers) == toset(["run:completed", "run:errored"])
    )
    error_message = "Only the Terraform output branch can drive this isolated HCP workspace."
  }
}

run "allow_only_named_log_group_and_build_repository" {
  command = plan
  module { source = "./project" }
  variables { project = merge(var.project, { stage = "active" }) }
  assert {
    condition = (
      length(aws_iam_role.identity) == 5 && length(aws_iam_role_policy.grant) == 5 &&
      alltrue([for key, role in aws_iam_role.identity :
        role.permissions_boundary == aws_iam_policy.boundary[key].arn &&
        aws_iam_role_policy.grant[key].role == role.name &&
        aws_iam_role_policy.grant[key].policy == aws_iam_policy.boundary[key].policy
      ]) &&
      one(jsondecode(aws_iam_role.identity["read"].assume_role_policy).Statement).Condition.StringEquals["token.actions.githubusercontent.com:job_workflow_ref"] == var.project.publisher_workflow &&
      aws_iam_role_policy.grant["plan"].policy == aws_iam_role_policy.grant["read"].policy &&
      jsondecode(aws_iam_role_policy.grant["plan"].policy).Statement == [
        {
          Effect    = "Allow"
          Action    = "logs:DescribeLogGroups"
          Resource  = "*"
          Condition = { StringEquals = { "aws:RequestedRegion" = "us-east-1" } }
        },
        {
          Effect   = "Allow"
          Action   = "logs:ListTagsForResource"
          Resource = "arn:aws:logs:us-east-1:111122223333:log-group:/ecs/alpha-production"
        },
      ] &&
      [for s in jsondecode(aws_iam_role_policy.grant["apply"].policy).Statement : s.Action] == [
        "logs:DescribeLogGroups", "logs:ListTagsForResource", "logs:CreateLogGroup", "logs:PutRetentionPolicy", "logs:TagResource"
      ] &&
      [for s in jsondecode(aws_iam_role_policy.grant["apply"].policy).Statement : s.Resource] == [
        "*",
        "arn:aws:logs:us-east-1:111122223333:log-group:/ecs/alpha-production",
        "arn:aws:logs:us-east-1:111122223333:log-group:/ecs/alpha-production:*",
        "arn:aws:logs:us-east-1:111122223333:log-group:/ecs/alpha-production:*",
        "arn:aws:logs:us-east-1:111122223333:log-group:/ecs/alpha-production"
      ] &&
      toset(jsondecode(aws_iam_role_policy.grant["apply"].policy).Statement[4].Condition["ForAllValues:StringEquals"]["aws:TagKeys"]) == toset(["Project", "Environment", "ManagedBy", "Workload", "Revision"])
    )
    error_message = "Grant metadata reads and bounded creation, retention and tagging only on this log group."
  }
  assert {
    condition = (
      aws_iam_role.identity["build"].name == "build-alpha" &&
      length(jsondecode(aws_iam_role_policy.grant["build"].policy).Statement) == 2 &&
      jsondecode(aws_iam_role_policy.grant["build"].policy).Statement[0].Action == "ecr:GetAuthorizationToken" &&
      jsondecode(aws_iam_role_policy.grant["build"].policy).Statement[1].Resource == "arn:aws:ecr:us-east-1:111122223333:repository/build/alpha" &&
      toset(jsondecode(aws_iam_role_policy.grant["build"].policy).Statement[1].Action) == toset([
        "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage",
        "ecr:BatchGetImage", "ecr:DescribeImages", "ecr:DescribeImageScanFindings"
      ])
    )
    error_message = "Isolate artifact publication from all infrastructure writes."
  }
}

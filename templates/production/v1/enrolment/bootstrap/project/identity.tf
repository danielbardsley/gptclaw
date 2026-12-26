resource "aws_secretsmanager_secret" "publisher" {
  name                    = "gptclaw/publisher/${var.id}"
  recovery_window_in_days = 30
  tags                    = { Project = var.id }
  lifecycle { prevent_destroy = true }
}

resource "aws_secretsmanager_secret_version" "publisher" {
  secret_id                = aws_secretsmanager_secret.publisher.id
  secret_string_wo         = var.publisher_key
  secret_string_wo_version = var.project.key_version
  # Preserve the generation on a keyless refresh. Rotation requires
  # a separately reviewed operation that retains this version address.
  lifecycle { prevent_destroy = true }
}

locals {
  github_claims = {
    "token.actions.githubusercontent.com:aud"                 = "sts.amazonaws.com"
    "token.actions.githubusercontent.com:sub"                 = var.project.subject
    "token.actions.githubusercontent.com:ref"                 = "refs/heads/main"
    "token.actions.githubusercontent.com:repository"          = local.repository
    "token.actions.githubusercontent.com:repository_id"       = tostring(var.project.repository_id)
    "token.actions.githubusercontent.com:repository_owner_id" = tostring(var.project.owner_id)
    "token.actions.githubusercontent.com:actor_id"            = tostring(var.project.operator_id)
  }
  github_roles = {
    publisher = "publish-${local.workspace}"
    read      = "read-${local.workspace}"
    build     = "build-${var.id}"
  }
  roles = merge(
    { for key, name in local.github_roles : key => {
      name   = name
      issuer = var.github_issuer
      claims = merge(local.github_claims, key == "build" ? {} : {
        "token.actions.githubusercontent.com:ref"              = "refs/heads/release/production"
        "token.actions.githubusercontent.com:sub"              = replace(var.project.subject, ":ref:refs/heads/main", ":ref:refs/heads/release/production")
        "token.actions.githubusercontent.com:job_workflow_ref" = var.project.publisher_workflow
      })
    } if key == "publisher" || local.active },
    { for phase in ["plan", "apply"] : phase => {
      name   = "deploy-${local.workspace}-${phase}"
      issuer = var.hcp_issuer
      claims = {
        "app.terraform.io:aud" = "aws.workload.identity"
        "app.terraform.io:sub" = "organization:${var.initial.organization}:project:${local.hcp_project}:workspace:${local.workspace}:run_phase:${phase}"
      }
    } if local.connected },
  )
}

resource "aws_iam_policy" "boundary" {
  for_each = local.roles
  name     = "${each.value.name}-boundary"
  policy   = local.policies[each.key]
  lifecycle { prevent_destroy = true }
}

resource "aws_iam_role" "identity" {
  for_each             = local.roles
  name                 = each.value.name
  permissions_boundary = aws_iam_policy.boundary[each.key].arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = each.value.issuer }
      Condition = { StringEquals = each.value.claims }
    }]
  })
  lifecycle { prevent_destroy = true }
}

# Inert HCP phases have deny-only boundaries and no identity policy.
resource "aws_iam_role_policy" "grant" {
  for_each = { for key, role in local.roles : key => role if key == "publisher" || local.active }
  name     = "enrolment"
  role     = aws_iam_role.identity[each.key].name
  policy   = local.policies[each.key]
  lifecycle { prevent_destroy = true }
}

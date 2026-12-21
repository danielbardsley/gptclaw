# The foundation owns trust. Existing issuers must have reviewed Terraform provenance.
resource "aws_iam_openid_connect_provider" "hcp" {
  count          = var.registry.hcp_oidc_exists ? 0 : 1
  url            = "https://app.terraform.io"
  client_id_list = ["aws.workload.identity"]
  lifecycle { prevent_destroy = true }
}
resource "aws_iam_openid_connect_provider" "github" {
  count          = var.registry.github_oidc_exists ? 0 : 1
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  lifecycle { prevent_destroy = true }
}
locals {
  runtime_roles = { for name in keys(local.entries) : name => [
    for suffix in ["blue", "green", "execution", "migration-execution", "scheduler"] :
    "${local.iam}:role/${name}-${suffix}"
  ] }
  iam            = "arn:aws:iam::${var.registry.account_id}"
  region_account = "${var.registry.region}:${var.registry.account_id}"
  hcp_issuer     = var.registry.hcp_oidc_exists ? "${local.iam}:oidc-provider/app.terraform.io" : aws_iam_openid_connect_provider.hcp[0].arn
  github_issuer  = var.registry.github_oidc_exists ? "${local.iam}:oidc-provider/token.actions.githubusercontent.com" : aws_iam_openid_connect_provider.github[0].arn
}

resource "aws_iam_role" "build" {
  for_each = var.registry.projects
  name     = "build-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.github_issuer }
      Condition = { StringEquals = {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        "token.actions.githubusercontent.com:sub" = "repo:${local.subject_repository[each.key]}:${each.value.operator_id == null ? "environment:build" : "ref:refs/heads/main"}"
      } }
    }]
  })
  lifecycle { prevent_destroy = true }
}
resource "aws_iam_role_policy" "build" {
  for_each = var.registry.projects
  role     = aws_iam_role.build[each.key].name
  name     = "immutable-builds"
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
    { Effect = "Allow", Action = [
      "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload",
      "ecr:PutImage", "ecr:DescribeImages", "ecr:DescribeImageScanFindings", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"
    ], Resource = aws_ecr_repository.build[each.key].arn }
  ] })
}
resource "aws_iam_role" "phase" {
  for_each = local.phases
  name     = "deploy-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.hcp_issuer }
      Condition = { StringEquals = {
        "app.terraform.io:aud" = "aws.workload.identity"
        "app.terraform.io:sub" = "organization:${var.registry.organization}:project:launch-${each.value.project}:workspace:${each.value.name}:run_phase:${each.value.phase}"
      } }
    }]
  })
  lifecycle { prevent_destroy = true }
}

# These permissions are a ceiling. The workload still needs a narrower role policy.
resource "aws_iam_policy" "runtime" {
  for_each = local.entries
  name     = "limit-${each.key}"
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
    { Effect = "Allow", Action = ["ecr:BatchGetImage", "ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer"], Resource = aws_ecr_repository.build[each.value.project].arn },
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "arn:aws:logs:${local.region_account}:log-group:/ecs/${each.key}*:*" },
    { Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = "arn:aws:secretsmanager:${local.region_account}:secret:${each.key}-*" },
    { Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = "arn:aws:secretsmanager:${local.region_account}:secret:rds!db-*", Condition = {
      ArnEquals = { "aws:PrincipalArn" = "${local.iam}:role/${each.key}-migration-execution" }
      ArnLike   = { "secretsmanager:ResourceTag/aws:rds:primaryDBInstanceArn" = "arn:aws:rds:${local.region_account}:db:${each.key}-*" }
    } },
    { Effect = "Allow", Action = ["ses:SendEmail", "ses:SendRawEmail"], Resource = [
      "arn:aws:ses:${local.region_account}:identity/${each.value.zone_name}",
      "arn:aws:ses:${local.region_account}:identity/*.${each.value.zone_name}",
      "arn:aws:ses:${local.region_account}:configuration-set/${each.key}*"
    ] },
    { Effect = "Allow", Action = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes", "sqs:ChangeMessageVisibility"], Resource = "arn:aws:sqs:${local.region_account}:${each.key}-*" },
    { Effect = "Allow", Action = "ecs:RunTask", Resource = "arn:aws:ecs:${local.region_account}:task-definition/${each.key}-*" },
    { Effect = "Allow", Action = "iam:PassRole", Resource = "${local.iam}:role/${each.key}-migration-execution", Condition = { StringEquals = { "iam:PassedToService" = "ecs-tasks.amazonaws.com" } } }
  ] })
  lifecycle { prevent_destroy = true }
}

# Additional grants are separately reviewed in the account foundation, never supplied by the product.
# No blanket deployment role. Services with no safe resource scope need a foundation-owned integration.
resource "aws_iam_role_policy" "phase" {
  for_each = local.phases
  role     = aws_iam_role.phase[each.key].name
  name     = "workspace"
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = ["ec2:DescribeAvailabilityZones", "ec2:DescribeRegions"], Resource = "*" },
    { Effect = "Allow", Action = ["iam:GetRole", "iam:ListRolePolicies", "iam:GetRolePolicy", "iam:ListAttachedRolePolicies"], Resource = local.runtime_roles[each.value.name] },
    { Effect = "Allow", Action = ["route53:GetHostedZone", "route53:ListResourceRecordSets", "route53:ListTagsForResource"], Resource = aws_route53_zone.zone[each.value.name].arn },
    { Effect = "Allow", Action = ["route53:GetChange"], Resource = "arn:aws:route53:::change/*" }
    ], [for rule in [
      { Effect = "Allow", Action = ["route53:ChangeResourceRecordSets"], Resource = aws_route53_zone.zone[each.value.name].arn },
      { Effect = "Allow", Action = ["iam:CreateRole"], Resource = local.runtime_roles[each.value.name], Condition = { StringEquals = { "iam:PermissionsBoundary" = aws_iam_policy.runtime[each.value.name].arn } } },
      { Effect = "Allow", Action = ["iam:TagRole", "iam:UntagRole", "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:DeleteRole", "iam:UpdateAssumeRolePolicy"], Resource = local.runtime_roles[each.value.name] },
      { Effect = "Allow", Action = "iam:PassRole", Resource = local.runtime_roles[each.value.name], Condition = { StringEquals = { "iam:PassedToService" = ["ecs-tasks.amazonaws.com", "scheduler.amazonaws.com"] } } }
    ] : rule if each.value.phase == "apply"], each.value.phase == "apply" && !each.value.static ? [
    # Provider role deletion checks for instance profiles even for ECS.
    { Effect = "Allow", Action = ["iam:ListInstanceProfilesForRole"], Resource = local.runtime_roles[each.value.name] }
  ] : []) })
}

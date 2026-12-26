locals {
  region_filter = { "aws:RequestedRegion" = var.initial.region }
  group         = "arn:aws:logs:${local.account}:log-group:/ecs/${local.workspace}"
  tags = {
    Project     = var.id
    Environment = "production"
    Workload    = local.workspace
    ManagedBy   = "Terraform"
  }
  request_tags = { for key, value in local.tags : "aws:RequestTag/${key}" => value }
  tag_keys     = concat(keys(local.tags), ["Revision"])

  # DescribeLogGroups is regional. Tag APIs require the unsuffixed group ARN.
  metadata = [
    {
      Effect    = "Allow"
      Action    = "logs:DescribeLogGroups"
      Resource  = "*"
      Condition = { StringEquals = local.region_filter }
    },
    {
      Effect   = "Allow"
      Action   = "logs:ListTagsForResource"
      Resource = local.group
    },
  ]
  writes = [
    {
      Effect   = "Allow"
      Action   = "logs:CreateLogGroup"
      Resource = "${local.group}:*"
      Condition = {
        StringEquals                = local.request_tags
        "ForAllValues:StringEquals" = { "aws:TagKeys" = keys(local.tags) }
      }
    },
    {
      Effect   = "Allow"
      Action   = "logs:PutRetentionPolicy"
      Resource = "${local.group}:*"
    },
    {
      Effect   = "Allow"
      Action   = "logs:TagResource"
      Resource = local.group
      Condition = {
        StringEqualsIfExists        = local.request_tags
        "ForAllValues:StringEquals" = { "aws:TagKeys" = local.tag_keys }
      }
    },
  ]
  inert = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Deny", Action = "logs:CreateLogGroup", Resource = "${local.group}:*" }]
  })

  policies = {
    publisher = jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = aws_secretsmanager_secret.publisher.arn
      }]
    })
    plan  = local.active ? jsonencode({ Version = "2012-10-17", Statement = local.metadata }) : local.inert
    apply = local.active ? jsonencode({ Version = "2012-10-17", Statement = concat(local.metadata, local.writes) }) : local.inert
    read  = jsonencode({ Version = "2012-10-17", Statement = local.metadata })
    build = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Effect    = "Allow"
          Action    = "ecr:GetAuthorizationToken"
          Resource  = "*"
          Condition = { StringEquals = local.region_filter }
        },
        {
          Effect = "Allow"
          Action = [
            "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload",
            "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage",
            "ecr:BatchGetImage", "ecr:DescribeImages", "ecr:DescribeImageScanFindings"
          ]
          Resource = "arn:aws:ecr:${local.account}:repository/build/${var.id}"
        }
      ]
    })
  }
}

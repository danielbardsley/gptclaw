# Service permissions belong to the account repository. The reference grants
# deliberately exclude account-wide mutators, secret reads and IAM delegation.
# Verify actual tag and resource-level support against the selected services
# during the isolated rehearsal before approving any target.
locals {
  metadata_reads = [
    "ec2:DescribeVpcs", "ec2:DescribeVpcAttribute", "ec2:DescribeSubnets", "ec2:DescribeInternetGateways",
    "ec2:DescribeNetworkInterfaces", "ec2:DescribeAddresses", "ec2:DescribeAddressesAttribute", "ec2:DescribeNatGateways", "ec2:DescribeRouteTables",
    "ec2:DescribeSecurityGroups", "ec2:DescribeSecurityGroupRules", "ec2:DescribeManagedPrefixLists",
    "elasticloadbalancing:DescribeLoadBalancers", "elasticloadbalancing:DescribeLoadBalancerAttributes",
    "elasticloadbalancing:DescribeListeners", "elasticloadbalancing:DescribeListenerAttributes",
    "elasticloadbalancing:DescribeListenerCertificates", "elasticloadbalancing:DescribeRules",
    "elasticloadbalancing:DescribeTargetGroups", "elasticloadbalancing:DescribeTargetGroupAttributes",
    "elasticloadbalancing:DescribeTags", "logs:DescribeLogGroups", "cloudwatch:DescribeAlarms",
    "application-autoscaling:DescribeScalableTargets", "application-autoscaling:DescribeScalingPolicies"
  ]
  alb = { for k, e in local.entries : k =>
    "arn:aws:elasticloadbalancing:${local.region_account}:loadbalancer/app/${k}-${substr(sha256(var.registry.region), 0, 4)}/*"
    if !e.static
  }
  # Resources with deterministic names do not depend on mutable ownership tags.
  resources = { for k, e in local.entries : k => [
    "arn:aws:logs:${local.region_account}:log-group:/ecs/${k}*",
    "arn:aws:ecs:${local.region_account}:cluster/${k}",
    "arn:aws:ecs:${local.region_account}:service/${k}/${k}-*",
    "arn:aws:ecs:${local.region_account}:task-definition/${k}-*",
    "arn:aws:elasticloadbalancing:${local.region_account}:*/app/${k}-*",
    "arn:aws:elasticloadbalancing:${local.region_account}:targetgroup/${k}-*",
    "arn:aws:cloudwatch:*:${var.registry.account_id}:alarm:${k}-*",
    "arn:aws:rds:${local.region_account}:db:${k}-*",
    "arn:aws:rds:${local.region_account}:pg:${k}-postgres",
    "arn:aws:rds:${local.region_account}:subgrp:${k}",
    "arn:aws:rds:${local.region_account}:snapshot:${k}-*",
    "arn:aws:secretsmanager:${local.region_account}:secret:${k}-*",
    "arn:aws:ses:${local.region_account}:identity/notify.${e.zone_name}",
    "arn:aws:ses:${local.region_account}:configuration-set/${k}",
    "arn:aws:sns:${local.region_account}:${k}-feedback*",
    "arn:aws:sqs:${local.region_account}:${k}-feedback",
    "arn:aws:scheduler:${local.region_account}:schedule/${k}/${k}-*",
    "arn:aws:scheduler:${local.region_account}:schedule-group/${k}",
    "arn:aws:wafv2:*:${var.registry.account_id}:*/webacl/${k}/*",
    "arn:aws:wafv2:*:${var.registry.account_id}:*/ipset/${k}-tester/*",
    "arn:aws:s3:::${k}-${substr(sha256(var.registry.region), 0, 4)}-${var.registry.account_id}-site",
    "arn:aws:s3:::${k}-${substr(sha256(var.registry.region), 0, 4)}-${var.registry.account_id}-site/*"
  ] }
  read_named = [
    "ecs:DescribeClusters", "ecs:DescribeServices", "ecs:ListTagsForResource",
    "logs:ListTagsForResource", "cloudwatch:ListTagsForResource", "cloudwatch:DescribeAlarms", "rds:DescribeDB*", "rds:ListTagsForResource",
    "secretsmanager:DescribeSecret", "secretsmanager:ListSecretVersionIds",
    "ses:GetEmailIdentity", "ses:GetConfigurationSet*", "ses:ListTagsForResource",
    "sns:GetTopicAttributes", "sns:GetSubscriptionAttributes", "sns:ListTagsForResource",
    "sqs:GetQueueAttributes", "sqs:ListQueueTags", "scheduler:GetSchedule*", "scheduler:ListTagsForResource",
    "wafv2:GetWebACL", "wafv2:GetWebACLForResource", "wafv2:GetIPSet", "wafv2:ListTagsForResource",
    "s3:GetBucket*", "s3:GetEncryptionConfiguration", "s3:GetLifecycleConfiguration", "s3:GetObject*",
    "s3:ListBucket", "s3:GetReplicationConfiguration", "s3:GetAccelerateConfiguration"
  ]
  write_named = [
    "ecs:CreateCluster", "ecs:UpdateCluster", "ecs:DeleteCluster", "ecs:CreateService", "ecs:UpdateService", "ecs:DeleteService",
    "ecs:RegisterTaskDefinition", "ecs:DeregisterTaskDefinition", "ecs:TagResource", "ecs:UntagResource",
    "logs:CreateLogGroup", "logs:PutRetentionPolicy", "logs:TagResource", "logs:UntagResource",
    "cloudwatch:PutMetricAlarm", "cloudwatch:DeleteAlarms", "cloudwatch:TagResource", "cloudwatch:UntagResource",
    "rds:CreateDBInstance", "rds:ModifyDBInstance", "rds:CreateDBParameterGroup", "rds:ModifyDBParameterGroup",
    "rds:ResetDBParameterGroup", "rds:CreateDBSubnetGroup", "rds:ModifyDBSubnetGroup", "rds:AddTagsToResource",
    "rds:RestoreDBInstanceToPointInTime", "secretsmanager:CreateSecret", "secretsmanager:PutSecretValue", "secretsmanager:TagResource",
    "ses:CreateEmailIdentity", "ses:PutEmailIdentityDkimSigningAttributes", "ses:PutEmailIdentityMailFromAttributes", "ses:PutEmailIdentityConfigurationSetAttributes", "ses:CreateConfigurationSet*",
    "ses:UpdateConfigurationSetEventDestination", "ses:PutConfigurationSet*", "ses:TagResource",
    "sns:CreateTopic", "sns:Subscribe", "sns:SetTopicAttributes", "sns:TagResource", "sns:Unsubscribe",
    "sqs:CreateQueue", "sqs:SetQueueAttributes", "sqs:TagQueue",
    "scheduler:CreateSchedule*", "scheduler:UpdateSchedule", "scheduler:DeleteSchedule*", "scheduler:TagResource",
    "wafv2:CreateWebACL", "wafv2:UpdateWebACL", "wafv2:CreateIPSet", "wafv2:UpdateIPSet", "wafv2:AssociateWebACL", "wafv2:TagResource",
    "elasticloadbalancing:CreateListener", "elasticloadbalancing:CreateRule", "elasticloadbalancing:ModifyListener",
    "elasticloadbalancing:ModifyRule", "elasticloadbalancing:DeleteRule", "elasticloadbalancing:AddTags",
    "elasticloadbalancing:ModifyLoadBalancerAttributes", "elasticloadbalancing:ModifyTargetGroupAttributes",
    "s3:CreateBucket", "s3:PutBucketVersioning", "s3:PutBucketPublicAccessBlock", "s3:PutBucketPolicy",
    "s3:PutBucketTagging", "s3:PutObject", "s3:PutObjectTagging", "s3:DeleteObject"
  ]
}

resource "aws_iam_policy" "read" {
  for_each = local.entries
  name     = "inspect-${each.key}"
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    # ECS does not support per-resource authorization of DescribeTaskDefinition.
    { Effect    = "Allow", Resource = "*",
      Action    = concat(local.metadata_reads, each.value.regional_task_metadata ? ["ecs:DescribeTaskDefinition"] : [])
      Condition = { StringEquals = { "aws:RequestedRegion" = var.registry.region } }
    },
    { Effect = "Allow", Action = local.read_named, Resource = local.resources[each.key] },
    { Effect = "Allow", Action = ["acm:DescribeCertificate", "acm:ListTagsForCertificate", "cloudfront:GetDistribution", "cloudfront:GetDistributionConfig", "cloudfront:ListTagsForResource", "cloudfront:GetVpcOrigin", "application-autoscaling:ListTagsForResource"], Resource = "*", Condition = { StringEquals = { "aws:ResourceTag/Workload" = each.key } } }
    ], each.value.static ? [] : [
    { Effect = "Allow", Action = "elasticloadbalancing:GetLoadBalancerWebACL", Resource = local.alb[each.key] }
  ]) })
}
resource "aws_iam_role_policy_attachment" "read" {
  for_each   = local.phases
  role       = aws_iam_role.phase[each.key].name
  policy_arn = aws_iam_policy.read[each.value.name].arn
}
resource "aws_iam_policy" "publish" {
  for_each = local.entries
  name     = "publish-${each.key}"
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = local.write_named, Resource = local.resources[each.key] }
    ], each.value.static ? [] : [
    { Effect = "Allow", Action = "elasticloadbalancing:CreateWebACLAssociation", Resource = local.alb[each.key] }
    ], each.value.static ? [] : [
    # The provider waits for a steady service during create and update.
    { Effect = "Allow", Action = ["ecs:ListServiceDeployments", "ecs:DescribeServiceDeployments"],
      Resource = [
        "arn:aws:ecs:${local.region_account}:service/${each.key}/${each.key}-*",
        "arn:aws:ecs:${local.region_account}:service-deployment/${each.key}/${each.key}-*/*"
      ]
    }
  ]) })
}
resource "aws_iam_role_policy_attachment" "publish" {
  for_each   = local.entries
  role       = aws_iam_role.phase["${each.key}-apply"].name
  policy_arn = aws_iam_policy.publish[each.key].arn
}

# A provider without support for a required condition must fail closed.
resource "aws_iam_role_policy" "tagged" {
  for_each = local.entries
  name     = "tagged-assets"
  role     = aws_iam_role.phase["${each.key}-apply"].name
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = [
      "ec2:CreateVpc", "ec2:CreateSubnet", "ec2:CreateInternetGateway", "ec2:AllocateAddress", "ec2:CreateNatGateway",
      "ec2:CreateRouteTable", "ec2:CreateSecurityGroup", "elasticloadbalancing:CreateLoadBalancer",
      "elasticloadbalancing:CreateTargetGroup", "cloudfront:CreateDistribution",
      "cloudfront:CreateVpcOrigin", "application-autoscaling:RegisterScalableTarget"
    ], Resource = "*", Condition = { StringEquals = { "aws:RequestTag/Workload" = each.key, "aws:RequestedRegion" = [var.registry.region, "us-east-1"] } } },
    # ACM has no certificate ARN at request time. Require DNS validation
    # of every requested name inside this environment's delegated zone.
    { Effect = "Allow", Action = "acm:RequestCertificate", Resource = "*",
      Condition = {
        StringEquals = {
          "aws:RequestTag/Workload" = each.key
          "aws:RequestedRegion"     = each.value.database_profile == "application" ? [var.registry.region] : distinct([var.registry.region, "us-east-1"])
          "acm:ValidationMethod"    = "DNS"
        }
        "ForAllValues:StringLike" = { "acm:DomainNames" = "*.${each.value.zone_name}" }
        Null                      = { "acm:DomainNames" = "false" }
    } },
    { Effect   = "Allow", Action = ["acm:AddTagsToCertificate", "cloudfront:TagResource", "application-autoscaling:TagResource"],
      Resource = ["arn:aws:acm:*:${var.registry.account_id}:certificate/*", "arn:aws:cloudfront::${var.registry.account_id}:distribution/*", "arn:aws:cloudfront::${var.registry.account_id}:vpcorigin/*", "arn:aws:application-autoscaling:${local.region_account}:scalable-target/*"],
    Condition = { StringEquals = { "aws:RequestTag/Workload" = each.key }, StringEqualsIfExists = { "aws:ResourceTag/Workload" = each.key } } },
    { Effect = "Allow", Action = ["ec2:CreateTags"], Resource = "arn:aws:ec2:${local.region_account}:*",
    Condition = { StringEquals = { "aws:RequestTag/Workload" = each.key, "ec2:CreateAction" = ["CreateVpc", "CreateSubnet", "CreateInternetGateway", "AllocateAddress", "CreateNatGateway", "CreateRouteTable", "CreateSecurityGroup", "AuthorizeSecurityGroupIngress", "AuthorizeSecurityGroupEgress"] } } },
    { Effect = "Allow", Action = [
      "ec2:ModifyVpcAttribute", "ec2:ModifySubnetAttribute", "ec2:AttachInternetGateway", "ec2:CreateSubnet",
      "ec2:CreateNatGateway", "ec2:CreateRouteTable", "ec2:CreateSecurityGroup", "ec2:CreateRoute", "ec2:DeleteRoute",
      "ec2:AssociateRouteTable", "ec2:DisassociateRouteTable", "ec2:ReplaceRouteTableAssociation",
      "ec2:AuthorizeSecurityGroupIngress", "ec2:AuthorizeSecurityGroupEgress", "ec2:RevokeSecurityGroupIngress",
      "ec2:RevokeSecurityGroupEgress", "cloudfront:UpdateDistribution", "cloudfront:UpdateVpcOrigin",
      "application-autoscaling:PutScalingPolicy", "application-autoscaling:DeleteScalingPolicy", "application-autoscaling:DeregisterScalableTarget", "application-autoscaling:TagResource", "application-autoscaling:RegisterScalableTarget"
    ], Resource = "*", Condition = { StringEquals = { "aws:ResourceTag/Workload" = each.key, "aws:RequestedRegion" = [var.registry.region, "us-east-1"] } } }
    ], each.value.static ? [] : [
    # The API evaluates both the existing group (above) and the tagged
    # rule being created. A new rule has request tags, not resource tags.
    { Effect    = "Allow", Action = ["ec2:AuthorizeSecurityGroupIngress", "ec2:AuthorizeSecurityGroupEgress"],
      Resource  = "arn:aws:ec2:${local.region_account}:security-group-rule/*"
      Condition = { StringEquals = { "aws:RequestTag/Workload" = each.key, "aws:RequestedRegion" = var.registry.region } }
    }
  ]) })
}

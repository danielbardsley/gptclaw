mock_provider "aws" {
  mock_resource "aws_route53_zone" {
    defaults = { name_servers = ["ns1.example.com", "ns2.example.com"], zone_id = "Z0000000000" }
  }
}
mock_provider "github" {}
mock_provider "tfe" {}

variables {
  registry = merge(jsondecode(file("tests/registry.json")), {
    region = "eu-west-2"
    projects = merge(jsondecode(file("tests/registry.json")).projects, {
      alpha = {
        repository = "alpha", reviewers = [10000]
        environments = {
          staging = merge(jsondecode(file("tests/registry.json")).projects.alpha.environments.staging, {
            database_profile = "application", secret_generation = 1, regional_task_metadata = true
          })
        }
      }
    })
  })
  database_inputs = {
    alpha-staging = { runtime = sha256("test-app"), migrator = sha256("test-job") }
  }
}

run "regional_definition_metadata_and_waf" {
  command = plan
  assert {
    condition = (
      jsondecode(aws_iam_policy.read["alpha-staging"].policy).Statement[0].Resource == "*" &&
      jsondecode(aws_iam_policy.read["alpha-staging"].policy).Statement[0].Condition.StringEquals["aws:RequestedRegion"] == "eu-west-2" &&
      contains(jsondecode(aws_iam_policy.read["alpha-staging"].policy).Statement[0].Action, "ecs:DescribeTaskDefinition") &&
      !strcontains(aws_iam_policy.read["alpha-staging"].policy, "GetSecretValue") &&
      !strcontains(aws_iam_policy.read["bravo-staging"].policy, "DescribeTaskDefinition")
    )
    error_message = "The resource-less ECS definition read must be restricted to the enrolled region and container profiles."
  }
  assert {
    condition = (
      local.alb["alpha-staging"] == "arn:aws:elasticloadbalancing:eu-west-2:000000000000:loadbalancer/app/alpha-staging-${substr(sha256("eu-west-2"), 0, 4)}/*" &&
      one([for s in jsondecode(aws_iam_policy.read["alpha-staging"].policy).Statement : s.Resource if s.Action == "elasticloadbalancing:GetLoadBalancerWebACL"]) == local.alb["alpha-staging"] &&
      one([for s in jsondecode(aws_iam_policy.publish["alpha-staging"].policy).Statement : s.Resource if s.Action == "elasticloadbalancing:CreateWebACLAssociation"]) == local.alb["alpha-staging"] &&
      !strcontains(aws_iam_policy.publish["bravo-staging"].policy, "CreateWebACLAssociation") &&
      !strcontains(aws_iam_policy.read["bravo-staging"].policy, "GetLoadBalancerWebACL")
    )
    error_message = "Bind WAF association to this product ALB and separate read from apply."
  }
}

run "steady_service_wait_is_scoped_to_the_apply_workload" {
  command = plan
  assert {
    condition = (
      one([for s in jsondecode(aws_iam_policy.publish["alpha-staging"].policy).Statement :
        toset(s.Resource) == toset([
          "arn:aws:ecs:eu-west-2:000000000000:service/alpha-staging/alpha-staging-*",
          "arn:aws:ecs:eu-west-2:000000000000:service-deployment/alpha-staging/alpha-staging-*/*"
        ]) if try(toset(s.Action) == toset(["ecs:ListServiceDeployments", "ecs:DescribeServiceDeployments"]), false)
      ]) &&
      !strcontains(aws_iam_policy.read["alpha-staging"].policy, "ServiceDeployments") &&
      !strcontains(aws_iam_policy.publish["bravo-staging"].policy, "ServiceDeployments")
    )
    error_message = "Only the container apply role needs its own service and deployment metadata."
  }
}

run "dns_validation_and_security_group_ownership" {
  command = plan
  assert {
    condition = one([
      for s in jsondecode(aws_iam_role_policy.tagged["alpha-staging"].policy).Statement : (
        s.Resource == "*" &&
        s.Condition.StringEquals["aws:RequestTag/Workload"] == "alpha-staging" &&
        one(s.Condition.StringEquals["aws:RequestedRegion"]) == "eu-west-2" &&
        s.Condition.StringEquals["acm:ValidationMethod"] == "DNS" &&
        s.Condition["ForAllValues:StringLike"]["acm:DomainNames"] == "*.alpha-test.example.com" &&
        s.Condition.Null["acm:DomainNames"] == "false"
      ) if s.Action == "acm:RequestCertificate"
    ])
    error_message = "Every requested certificate name must be present, delegated and DNS validated in the approved region."
  }
  assert {
    condition = (
      one([for s in jsondecode(aws_iam_role_policy.tagged["alpha-staging"].policy).Statement :
        s.Condition.StringEquals["aws:RequestTag/Workload"] == "alpha-staging" &&
        s.Condition.StringEquals["aws:RequestedRegion"] == "eu-west-2" &&
        toset(s.Action) == toset(["ec2:AuthorizeSecurityGroupIngress", "ec2:AuthorizeSecurityGroupEgress"])
        if s.Resource == "arn:aws:ec2:eu-west-2:000000000000:security-group-rule/*"
      ]) &&
      one([for s in jsondecode(aws_iam_role_policy.tagged["alpha-staging"].policy).Statement :
        s.Condition.StringEquals["aws:ResourceTag/Workload"] == "alpha-staging"
        if s.Resource == "*" && try(contains(s.Action, "ec2:AuthorizeSecurityGroupIngress"), false)
      ])
    )
    error_message = "Require the target group's ownership and the new rule's request tag."
  }
}

run "ecs_cleanup_cannot_change_instance_profiles" {
  command = plan
  override_resource {
    target          = aws_route53_zone.zone["alpha-staging"]
    override_during = plan
    values = {
      arn          = "arn:aws:route53:::hostedzone/Z0000000000"
      name_servers = ["ns1.example.com", "ns2.example.com"]
      zone_id      = "Z0000000000"
    }
  }
  override_resource {
    target          = aws_iam_policy.runtime["alpha-staging"]
    override_during = plan
    values          = { arn = "arn:aws:iam::000000000000:policy/limit-alpha-staging" }
  }
  assert {
    condition = (
      toset(one([for s in jsondecode(aws_iam_role_policy.phase["alpha-staging-apply"].policy).Statement :
        s.Resource if try(contains(s.Action, "iam:ListInstanceProfilesForRole"), false)
      ])) == toset(local.runtime_roles["alpha-staging"]) &&
      !strcontains(aws_iam_role_policy.phase["alpha-staging-plan"].policy, "ListInstanceProfilesForRole") &&
      !strcontains(aws_iam_role_policy.phase["alpha-staging-apply"].policy, "RemoveRoleFromInstanceProfile")
    )
    error_message = "On role retirement check only the environment's role attachments. Unknown instance profiles must block deletion."
  }
}

run "regional_task_metadata_requires_explicit_enrollment" {
  command = plan
  variables {
    registry        = jsondecode(file("tests/registry.json"))
    database_inputs = {}
  }
  assert {
    condition     = !strcontains(aws_iam_policy.read["alpha-staging"].policy, "DescribeTaskDefinition")
    error_message = "Do not extend metadata access to an existing project implicitly."
  }
}

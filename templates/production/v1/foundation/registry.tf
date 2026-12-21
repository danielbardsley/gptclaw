variable "registry" {
  description = "Reviewed account registration. Each project reserves a /16 per environment even before adding networked services."
  type = object({
    account_id         = string
    region             = string
    organization       = string
    github_owner       = string
    parent_zone        = string
    parent_zone_id     = string
    hcp_oidc_exists    = bool
    github_oidc_exists = bool
    budget_usd         = number
    alert_email        = string
    reserved_cidrs     = set(string)
    capacity           = map(number)
    retired            = set(string)
    projects = map(object({
      repository  = string
      reviewers   = optional(set(number), [])
      operator_id = optional(number)
      github_identity = optional(object({
        owner_id        = number
        repository_id   = number
        required_checks = optional(set(string), [])
      }))
      environments = map(object({
        domain                 = string
        static                 = optional(bool, false)
        secret_generation      = optional(number, 0)
        database_profile       = optional(string, "pilot")
        regional_task_metadata = optional(bool, false)
        cidr                   = string
        budget_usd             = number
        # Include blue/green overlap and failover capacity.
        peak = map(number)
      }))
    }))
  })
  validation {
    condition = (
      can(regex("^[0-9]{12}$", var.registry.account_id)) &&
      can(regex("^[a-z]{2}-[a-z]+-[0-9]+$", var.registry.region)) &&
      can(regex("^[a-zA-Z0-9-]+$", var.registry.github_owner)) &&
      can(regex("^[A-Za-z0-9_-]+$", var.registry.organization)) &&
      can(regex("^[a-z0-9.-]+[.][a-z]+$", var.registry.parent_zone)) &&
      can(regex("^Z[A-Z0-9]+$", var.registry.parent_zone_id)) &&
      var.registry.budget_usd > 0 &&
      alltrue([for ip in var.registry.reserved_cidrs : try(cidrsubnet(ip, 0, 0) == ip && endswith(ip, "/16"), false)])
    )
    error_message = "Check the account, region, parent zone, organization and reserved /16 blocks."
  }
  validation {
    condition = length(distinct([for p in var.registry.projects : lower(p.repository)])) == length(var.registry.projects) && alltrue([
      for id, p in var.registry.projects : (
        can(regex("^[a-z][a-z0-9]{2,11}$", id)) &&
        !contains(var.registry.retired, id) &&
        can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]+$", p.repository)) &&
        (p.github_identity == null ? true : (
          alltrue([for n in [p.github_identity.owner_id, p.github_identity.repository_id] : n > 0 && floor(n) == n]) &&
          alltrue([for check in p.github_identity.required_checks : length(trimspace(check)) > 0])
        )) &&
        length(p.environments) > 0 &&
        alltrue([for env, v in p.environments :
          contains(["staging", "production"], env) &&
          can(regex("^[a-z][a-z0-9-]{0,55}[a-z0-9]$", v.domain)) &&
          try(cidrsubnet(v.cidr, 0, 0) == v.cidr && can(regex("^10[.][0-9]+[.]0[.]0/16$", v.cidr)), false) &&
          v.budget_usd > 0 &&
          (v.database_profile == "pilot" || (v.database_profile == "application" && v.secret_generation > 0)) &&
          v.secret_generation >= 0 && v.secret_generation == floor(v.secret_generation) && (!v.static || (v.secret_generation == 0 && !v.regional_task_metadata)) &&
          alltrue([for n in values(v.peak) : n >= 0 && n == floor(n)]) &&
          toset(keys(v.peak)) == toset(keys(var.registry.capacity))
        ])
      )
    ])
    error_message = "Invalid project, repository, environment, network, quota or database profile. Use application only for an enrolled database."
  }
  validation {
    condition = alltrue([for p in values(var.registry.projects) :
      p.operator_id == null ? length(p.reviewers) > 0 && length(p.reviewers) <= 6 : (
        length(p.reviewers) == 0 &&
        p.operator_id > 0 && floor(p.operator_id) == p.operator_id &&
        try(p.operator_id == p.github_identity.owner_id && length(p.github_identity.required_checks) == 0, false) &&
        alltrue([for env in values(p.environments) : !env.static])
      )
    ])
    error_message = "Choose one to six reviewers or a sole operator whose numeric ID matches the pinned GitHub owner. The sole operator profile excludes static sites and required_checks."
  }
}

locals {
  entries = merge({}, [for project, p in var.registry.projects : {
    for env, e in p.environments : "${project}-${env}" => merge(e, {
      project   = project, repository = p.repository, environment = env
      zone_name = "${e.domain}.${var.registry.parent_zone}"
    })
  }]...)
  phases = merge({}, [for name, e in local.entries : {
    for phase in ["plan", "apply"] : "${name}-${phase}" => merge(e, { name = name, phase = phase })
  }]...)
  networks = concat([for e in local.entries : e.cidr], tolist(var.registry.reserved_cidrs))
  zones    = [for e in local.entries : e.zone_name]
}

resource "terraform_data" "admission" {
  input = sort(keys(local.entries))
  lifecycle {
    precondition {
      condition     = length(distinct(local.zones)) == length(local.zones) && length(distinct(local.networks)) == length(local.networks)
      error_message = "Duplicate DNS delegation or CIDR reservation."
    }
    precondition {
      condition = (
        sum(concat([0], [for e in local.entries : e.budget_usd])) <= var.registry.budget_usd &&
        alltrue([for k in ["vpc", "addresses", "alb", "rds", "compute", "certificates", "mail"] : contains(keys(var.registry.capacity), k)]) &&
        alltrue([for k, n in var.registry.capacity : n >= sum(concat([0], [for e in local.entries : lookup(e.peak, k, 0)]))])
      )
      error_message = "Insufficient unreserved quota or budget. Include overlap and shared resource overhead."
    }
  }
}

resource "aws_route53_zone" "zone" {
  for_each   = local.entries
  name       = each.value.zone_name
  depends_on = [terraform_data.admission]
  tags       = { Project = each.value.project, Environment = each.value.environment }
  lifecycle { prevent_destroy = true }
}
resource "aws_route53_record" "delegate" {
  for_each        = local.entries
  zone_id         = var.registry.parent_zone_id
  name            = each.value.zone_name
  type            = "NS"
  ttl             = 300
  records         = aws_route53_zone.zone[each.key].name_servers
  allow_overwrite = false
}
resource "aws_ecr_repository" "build" {
  for_each             = var.registry.projects
  name                 = "build/${each.key}"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "AES256" }
  tags = { Project = each.key }
  lifecycle { prevent_destroy = true }
}
resource "aws_sns_topic" "alerts" {
  for_each = local.entries
  name     = "${each.key}-alerts"
  tags     = { Project = each.value.project, Environment = each.value.environment }
}
resource "aws_sns_topic_subscription" "alerts" {
  for_each  = local.entries
  topic_arn = aws_sns_topic.alerts[each.key].arn
  protocol  = "email"
  endpoint  = var.registry.alert_email
}
resource "aws_budgets_budget" "limit" {
  for_each     = merge({ account = var.registry.budget_usd }, { for k, e in local.entries : k => e.budget_usd })
  name         = "launch-${each.key}"
  budget_type  = "COST"
  limit_unit   = "USD"
  limit_amount = tostring(each.value)
  time_unit    = "MONTHLY"
  dynamic "cost_filter" {
    for_each = each.key == "account" ? {} : { Workload = each.key }
    content {
      name   = "TagKeyValue"
      values = [join("$", [cost_filter.key, cost_filter.value])]
    }
  }
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.registry.alert_email]
  }
}

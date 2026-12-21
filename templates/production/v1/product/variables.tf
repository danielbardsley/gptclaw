# Foundation output copied by the protected enrollment workflow. No remote-state reads.
variable "registration" {
  type = object({
    project                  = string
    environment              = string
    account_id               = string
    region                   = string
    zone_name                = string
    zone_id                  = string
    cidr                     = string
    boundary_arn             = string
    alert_topic_arn          = string
    edge_alert_topic_arn     = string
    origin_access_control_id = string
    registry_url             = string
  })
  nullable = false
  validation {
    condition = (
      can(regex("^[a-z][a-z0-9]{2,11}$", var.registration.project)) &&
      contains(["staging", "production"], var.registration.environment) &&
      can(regex("^[0-9]{12}$", var.registration.account_id)) &&
      can(regex("^[a-z]{2}-[a-z]+-[0-9]$", var.registration.region)) &&
      can(regex("^[a-z0-9][a-z0-9.-]+[.][a-z]+$", var.registration.zone_name)) &&
      can(regex("^Z[A-Z0-9]+$", var.registration.zone_id)) &&
      var.registration.boundary_arn == "arn:aws:iam::${var.registration.account_id}:policy/limit-${var.registration.project}-${var.registration.environment}" &&
      startswith(var.registration.alert_topic_arn, "arn:aws:sns:${var.registration.region}:${var.registration.account_id}:") &&
      startswith(var.registration.edge_alert_topic_arn, "arn:aws:sns:us-east-1:${var.registration.account_id}:") &&
      var.registration.registry_url == "${var.registration.account_id}.dkr.ecr.${var.registration.region}.amazonaws.com/build/${var.registration.project}" &&
      can(regex("^10[.][0-9]+[.]0[.]0/16$", var.registration.cidr)) && try(cidrsubnet(var.registration.cidr, 0, 0) == var.registration.cidr, false)
    )
    error_message = "Use the exact enrolled AWS account, project, region, delegated zone, IAM boundary, registry, alerts and VPC allocation (10.x.0.0/16)."
  }
}

variable "release" {
  description = "Reviewed non-secret deployment configuration. A closed release has no customer route."
  type = object({
    ingress           = string
    host              = string
    traffic           = optional(string, "closed")
    probe_ip          = optional(string)
    slots             = optional(map(string), {})
    active            = optional(string, "blue")
    database          = optional(bool, false)
    email_enabled     = optional(bool, false)
    mail              = optional(string, "off")
    secret_generation = optional(number, 1)
    count             = optional(number, 2)
    max_count         = optional(number, 4)
    rate_limit        = optional(number, 600)
    static_files      = optional(map(object({ sha256 = string, content_type = string })), {})
  })
  nullable = false
  validation {
    condition = (
      contains(["regional", "edge", "static"], var.release.ingress) &&
      can(regex("^[a-z][a-z0-9-]{0,30}[a-z0-9]$", var.release.host)) &&
      contains(["closed", "restricted", "public"], var.release.traffic) &&
      (var.release.probe_ip == null ? var.release.traffic != "restricted" : can(cidrnetmask("${var.release.probe_ip}/32"))) &&
      contains(["off", "restricted", "live"], var.release.mail) &&
      (var.release.mail == "off" || (var.release.email_enabled && var.release.traffic != "closed")) &&
      (var.release.mail != "live" || (var.registration.environment == "production" && var.release.traffic == "public")) &&
      var.release.count >= 1 && var.release.count <= var.release.max_count && var.release.max_count <= 50 &&
      floor(var.release.count) == var.release.count && floor(var.release.max_count) == var.release.max_count &&
      var.release.rate_limit >= 10 && var.release.rate_limit <= 2000000000 &&
      var.release.secret_generation >= 1 && floor(var.release.secret_generation) == var.release.secret_generation
    )
    error_message = "Check host, ingress, traffic, restricted tester IPv4, capacity, rate and sending policy. Live delivery requires public production."
  }
  validation {
    condition = var.release.ingress == "static" ? (
      !var.release.database && !var.release.email_enabled && length(var.release.slots) == 0 &&
      can(regex("^[A-Z0-9]{8,64}$", var.registration.origin_access_control_id)) &&
      contains(keys(var.release.static_files), "index.html") &&
      alltrue([for path, file in var.release.static_files :
        can(regex("^[A-Za-z0-9_-][A-Za-z0-9._/-]*$", path)) && !strcontains(path, "..") && !strcontains(path, "//") &&
        can(regex("^[a-f0-9]{64}$", file.sha256)) && can(regex("^[a-z]+/[a-zA-Z0-9.+-]+$", file.content_type))
      ])
      ) : (
      length(var.release.static_files) == 0 && contains(keys(var.release.slots), var.release.active) &&
      alltrue([for k, d in var.release.slots : contains(["blue", "green"], k) && can(regex("^sha256:[a-f0-9]{64}$", d))])
    )
    error_message = "Static releases require reviewed checksummed files including index.html only. Dynamic releases require an active blue or green slot with immutable digests."
  }
}

variable "database" {
  type = object({
    version        = string
    instance_class = string
    multi_az       = bool
    storage_gib    = number
    backup_days    = number
    restores       = optional(map(string), {})
    selected       = optional(string, "primary")
  })
  default = null
  validation {
    condition = var.database == null ? !var.release.database : (
      var.release.database && can(regex("^1[67][.][0-9]+$", var.database.version)) &&
      var.database.storage_gib >= 20 && var.database.backup_days >= 7 && var.database.backup_days <= 35 &&
      (var.database.selected == "primary" || contains(keys(var.database.restores), var.database.selected)) &&
      alltrue([for k, t in var.database.restores : can(regex("^restore-[a-z0-9]{1,20}$", k)) && can(timecmp(t, t))])
    )
    error_message = "Supply RDS PostgreSQL 16/17 settings only for database releases. Select primary or a named restore with exact UTC recovery time."
  }
}

variable "migration" {
  type = object({
    digest             = string
    slot               = string
    at                 = string
    prior_schema       = number
    rotate             = optional(bool, false)
    backup_id          = optional(string, "")
    backup_verified_at = optional(number, 0)
  })
  default = null
  validation {
    condition = var.migration == null ? true : (
      var.release.database && contains(keys(var.release.slots), var.migration.slot) &&
      can(regex("^[a-f0-9]{64}$", var.migration.digest)) &&
      can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$", var.migration.at)) &&
      can(timecmp("${var.migration.at}Z", "${var.migration.at}Z")) &&
      (!var.migration.rotate || (var.release.traffic == "closed" && var.release.secret_generation >= 2 && var.migration.prior_schema == 2)) &&
      (var.migration.prior_schema != 1 || var.release.active != var.migration.slot) &&
      (var.migration.prior_schema == 0 ? (var.release.traffic == "closed" && var.migration.backup_id == "") :
        var.migration.prior_schema == (var.migration.rotate ? 2 : 1) && var.migration.backup_verified_at > 0 &&
      startswith(reverse(split(":", var.migration.backup_id))[0], "${var.registration.project}-${var.registration.environment}-${try(var.database.selected, "primary")}-"))
    )
    error_message = "Initialization requires closed traffic. Upgrades require a restore-tested backup for the selected instance. Bind the slot, digest and UTC schedule."
  }
}

variable "secrets" {
  type      = object({ runtime = string, migrator = string, users = string })
  default   = null
  sensitive = true
  ephemeral = true
  validation {
    condition = var.secrets == null ? !var.release.database : (
      var.release.database && length(var.secrets.runtime) >= 32 && length(var.secrets.migrator) >= 32 &&
      var.secrets.runtime != var.secrets.migrator && can(keys(jsondecode(var.secrets.users)))
    )
    error_message = "Database releases require distinct high-entropy credentials and a JSON user map via protected ephemeral input."
  }
}

locals {
  r            = var.registration
  name         = "${local.r.project}-${local.r.environment}"
  short        = "${local.name}-${substr(sha256(local.r.region), 0, 4)}"
  hostname     = "${var.release.host}.${local.r.zone_name}"
  static       = var.release.ingress == "static"
  edge         = var.release.ingress == "edge"
  cdn          = local.edge || local.static
  network      = local.static ? 0 : 1
  mail         = var.release.email_enabled ? 1 : 0
  slots        = var.release.slots
  db           = var.release.database ? 1 : 0
  migrate      = var.migration == null ? 0 : 1
  registry_arn = "arn:aws:ecr:${local.r.region}:${local.r.account_id}:repository/${split(".amazonaws.com/", local.r.registry_url)[1]}"
}

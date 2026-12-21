# Values are supplied by the protected foundation's existing secret source.
# Only generation counters and workspace names are part of the registration.
variable "database_inputs" {
  type      = map(object({ runtime = string, migrator = string, users = optional(string) }))
  ephemeral = true
  sensitive = true
  default   = {}
}

# The field names are public. Their values stay ephemeral.
locals {
  database_fields = { for k, e in local.entries :
    k => e.database_profile == "application" ? ["runtime", "migrator"] : ["runtime", "migrator", "users"]
    if e.secret_generation > 0
  }
}

resource "tfe_variable" "database" {
  for_each     = { for k, e in local.entries : k => e if e.secret_generation > 0 }
  workspace_id = tfe_workspace.app[each.key].id
  key          = "TF_VAR_secrets"
  category     = "env"
  sensitive    = true
  # Keep the pilot contract stable. Application-owned accounts never need
  # an example directory or a placeholder value in the product workspace.
  value_wo = jsonencode({
    for field in local.database_fields[each.key] : field => var.database_inputs[each.key][field]
  })
  value_wo_version = each.value.secret_generation
  lifecycle {
    precondition {
      condition = try(
        each.value.database_profile == "application" ? (
          var.database_inputs[each.key].users == null &&
          length(var.database_inputs[each.key].runtime) >= 32 &&
          length(var.database_inputs[each.key].migrator) >= 32 &&
          var.database_inputs[each.key].runtime != var.database_inputs[each.key].migrator
        ) : length(trimspace(var.database_inputs[each.key].users)) > 0,
        false
      )
      error_message = "Provide database inputs for this environment. Application profiles require two distinct credentials of at least 32 characters and no users. Pilots require a user directory."
    }
  }
}

# Creating an origin access control is account-wide. Product state gets only its own ID.
resource "aws_cloudfront_origin_access_control" "site" {
  for_each                          = { for k, e in local.entries : k => e if e.static }
  name                              = "launch-${each.key}"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_iam_role_policy" "database" {
  for_each = { for k, e in local.entries : k => e if e.secret_generation > 0 }
  role     = aws_iam_role.phase["${each.key}-apply"].name
  name     = "rds-managed-primary"
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["kms:DescribeKey"], Resource = "arn:aws:kms:${local.region_account}:key/*",
    Condition = { StringEquals = { "kms:ViaService" = ["secretsmanager.${var.registry.region}.amazonaws.com", "rds.${var.registry.region}.amazonaws.com"] } } },
    { Effect   = "Allow", Action = ["secretsmanager:CreateSecret", "secretsmanager:TagResource"],
      Resource = "arn:aws:secretsmanager:${local.region_account}:secret:rds!db-*",
      Condition = { "ForAnyValue:StringEquals" = { "aws:CalledVia" = "rds.amazonaws.com" },
    ArnLike = { "aws:RequestTag/aws:rds:primaryDBInstanceArn" = "arn:aws:rds:${local.region_account}:db:${each.key}-*" } } }
  ] })
}

# The approved credential issuer seals each team credential with its exact
# GitHub environment public key. Only ciphertext reaches this provider.
variable "sealed_phase_tokens" {
  type        = map(object({ key_id = string, ciphertext = string }))
  sensitive   = true
  default     = {}
  description = "Protected HCP input. Keys are project-environment-phase. Empty during initial gate creation."
  validation {
    condition = alltrue([for key, binding in var.sealed_phase_tokens :
      contains(keys(local.phases), key) && length(binding.key_id) > 0 && length(binding.ciphertext) > 64
    ])
    error_message = "Provide one sealed binding per selected, enrolled phase."
  }
}
resource "github_actions_environment_secret" "phase" {
  for_each        = nonsensitive(toset(keys(var.sealed_phase_tokens)))
  repository      = local.phases[each.key].repository
  environment     = github_repository_environment.gate[each.key].environment
  secret_name     = "HCP_TOKEN"
  key_id          = var.sealed_phase_tokens[each.key].key_id
  value_encrypted = var.sealed_phase_tokens[each.key].ciphertext
  depends_on      = [github_repository_environment_deployment_policy.main, tfe_team_access.phase]
}

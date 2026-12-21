locals {
  databases = var.database == null ? {} : merge({ primary = null }, var.database.restores)
  target    = var.database == null ? null : aws_db_instance.database[var.database.selected]
}

resource "aws_db_subnet_group" "private" {
  count      = local.db
  name       = local.name
  subnet_ids = [for i in keys(local.zones) : aws_subnet.tier["database-${i}"].id]
}

resource "aws_db_parameter_group" "postgres" {
  count  = local.db
  name   = "${local.name}-postgres"
  family = "postgres${split(".", var.database.version)[0]}"
  parameter {
    name         = "rds.force_ssl"
    value        = "1"
    apply_method = "pending-reboot"
  }
  # Keep auth material out of statement and error logs.
  parameter {
    name  = "log_statement"
    value = "none"
  }
  parameter {
    name  = "log_min_error_statement"
    value = "panic"
  }
}

resource "aws_db_instance" "database" {
  for_each                    = local.databases
  identifier                  = "${local.name}-${each.key}"
  engine                      = "postgres"
  engine_version              = var.database.version
  auto_minor_version_upgrade  = false
  instance_class              = var.database.instance_class
  allocated_storage           = var.database.storage_gib
  storage_type                = "gp3"
  multi_az                    = var.database.multi_az
  publicly_accessible         = false
  db_subnet_group_name        = aws_db_subnet_group.private[0].name
  parameter_group_name        = aws_db_parameter_group.postgres[0].name
  vpc_security_group_ids      = [aws_security_group.tier["database"].id]
  storage_encrypted           = true
  db_name                     = each.key == "primary" ? "pilot" : null
  username                    = each.key == "primary" ? "pilot_admin" : null
  manage_master_user_password = true
  backup_retention_period     = var.database.backup_days
  backup_window               = "02:00-03:00"
  maintenance_window          = "sun:04:00-sun:05:00"
  copy_tags_to_snapshot       = true
  deletion_protection         = true
  delete_automated_backups    = false
  skip_final_snapshot         = false
  final_snapshot_identifier   = "${local.name}-${each.key}-final"
  dynamic "restore_to_point_in_time" {
    for_each = each.key == "primary" ? [] : [each.value]
    content {
      source_db_instance_identifier = "${local.name}-primary"
      restore_time                  = restore_to_point_in_time.value
    }
  }
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_secretsmanager_secret" "application" {
  for_each                = toset(var.release.database ? ["runtime", "migrator", "users"] : [])
  name                    = "${local.name}-${each.key}"
  recovery_window_in_days = 30
  lifecycle {
    prevent_destroy = true
  }
}

# The write-only field sends a new version on a reviewed generation change.
# No read of secret plaintext is required to create task definitions.
resource "aws_secretsmanager_secret_version" "application" {
  for_each                 = aws_secretsmanager_secret.application
  secret_id                = each.value.id
  secret_string_wo         = var.secrets[each.key]
  secret_string_wo_version = var.release.secret_generation
}

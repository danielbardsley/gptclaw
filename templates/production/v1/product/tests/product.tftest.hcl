mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["us-west-2a", "us-west-2b"] }
  }
}

variables {
  registration = {
    project                  = "alpha"
    environment              = "staging"
    account_id               = "123456789012"
    region                   = "us-west-2"
    zone_name                = "staging.alpha.example.com"
    zone_id                  = "Z01234567890"
    cidr                     = "10.12.0.0/16"
    boundary_arn             = "arn:aws:iam::123456789012:policy/limit-alpha-staging"
    alert_topic_arn          = "arn:aws:sns:us-west-2:123456789012:alpha-staging-alerts"
    edge_alert_topic_arn     = "arn:aws:sns:us-east-1:123456789012:alpha-staging-edge-alerts"
    origin_access_control_id = "EXAMPLEORIGIN123"
    registry_url             = "123456789012.dkr.ecr.us-west-2.amazonaws.com/build/alpha"
  }
  release = {
    ingress = "regional", host = "api", slots = { blue = "sha256:${sha256("api")}" }
  }
}
run "regional_closed" {
  command = plan
  assert {
    condition     = length(aws_route53_record.public) == 0 && length(aws_lb_listener_rule.live) == 0 && length(aws_iam_role_policy.sender) == 0 && length(aws_cloudfront_distribution.site) == 0
    error_message = "Closed regional API leaked DNS, public traffic or sending."
  }
  assert {
    condition     = length(aws_db_instance.database) == 0 && length(aws_sesv2_email_identity.sender) == 0 && length(aws_ecs_service.app) == 1 && !one(aws_ecs_service.app["blue"].network_configuration).assign_public_ip
    error_message = "An API without data or mail must deploy private tasks only."
  }
}
run "static" {
  command = plan
  variables {
    release = {
      ingress      = "static", traffic = "public", host = "www"
      static_files = { "index.html" = { sha256 = "06e8a917918caa1f867c9db237e04af4436a9c80c2a4f53258488faf77cd9bfd", content_type = "text/html" } }
    }
  }
  assert {
    condition     = length(aws_vpc.product) == 0 && length(aws_ecs_service.app) == 0 && length(aws_db_instance.database) == 0 && length(aws_sesv2_email_identity.sender) == 0 && length(aws_s3_object.site) == 1 && aws_s3_bucket_public_access_block.site[0].restrict_public_buckets && one(aws_cloudfront_distribution.site[0].origin).origin_access_control_id == var.registration.origin_access_control_id
    error_message = "Static export should provision only private objects and the protected edge."
  }
}
run "edge_upgrade" {
  command = plan
  variables {
    release = {
      ingress = "edge", host = "app", traffic = "restricted", probe_ip = "192.0.2.1"
      slots   = { blue = "sha256:${sha256("prior")}", green = "sha256:${sha256("candidate")}" }
      active  = "blue", database = true, email_enabled = true, mail = "restricted"
    }
    database  = { version = "17.5", multi_az = true, instance_class = "db.t4g.medium", storage_gib = 30, backup_days = 14, restores = { "restore-a" = "2026-11-30T01:30:00Z" } }
    migration = { slot = "green", digest = sha256("migration"), at = "2030-01-10T12:30:00", prior_schema = 1, backup_id = "alpha-staging-primary-verified", backup_verified_at = 1894275000 }
    secrets   = { runtime = sha256("runtime"), migrator = sha256("migrator"), users = "{}" }
  }
  assert {
    condition     = aws_lb.app[0].internal && length(aws_cloudfront_vpc_origin.app) == 1 && one(aws_cloudfront_distribution.site[0].default_cache_behavior).cache_policy_id == "4135ea2d-6df8-44a3-9df3-4b5a84be39ad" && length(aws_acm_certificate.site) == 2
    error_message = "Private origin, disabled shared caching and both TLS certificates required."
  }
  assert {
    condition     = length(aws_ecs_service.app) == 1 && contains(keys(aws_ecs_service.app), "blue") && length(aws_lb_listener_rule.live) == 3 && length(aws_iam_role_policy.sender) == 1 && length(aws_sesv2_configuration_set_event_destination.feedback) == 1 && length(aws_route53_record.dkim) == 3 && aws_sesv2_email_identity_mail_from_attributes.sender[0].behavior_on_mx_failure == "REJECT_MESSAGE"
    error_message = "Before the schema is verified only the prior service may serve and send."
  }
  assert {
    condition     = length(aws_db_instance.database) == 2 && alltrue([for db in aws_db_instance.database : db.storage_encrypted && db.deletion_protection && !db.publicly_accessible && db.manage_master_user_password]) && length(aws_scheduler_schedule.migration) == 1
    error_message = "Retain both protected instances and schedule only one migration."
  }
}
run "reject_mutable" {
  command = plan
  variables {
    release = { ingress = "regional", host = "app", slots = { blue = "latest" } }
  }
  expect_failures = [var.release]
}
run "reject_live_staging" {
  command = plan
  variables {
    release = { ingress = "regional", host = "app", slots = { blue = "sha256:${sha256("app")}" }, email_enabled = true, traffic = "public", mail = "live" }
  }
  expect_failures = [var.release]
}
run "initialize_before_services" {
  command = plan
  variables {
    release   = { ingress = "regional", host = "app", slots = { blue = "sha256:${sha256("new")}" }, database = true, email_enabled = true }
    database  = { version = "17.5", multi_az = false, instance_class = "db.t4g.medium", storage_gib = 30, backup_days = 14 }
    migration = { slot = "blue", digest = sha256("migration"), at = "2030-01-10T12:30:00", prior_schema = 0 }
    secrets   = { runtime = sha256("runtime"), migrator = sha256("migrator"), users = "{}" }
  }
  assert {
    condition     = length(aws_scheduler_schedule.migration) == 1 && length(aws_ecs_service.app) == 0 && length(aws_route53_record.public) == 0 && length(aws_iam_role_policy.sender) == 0
    error_message = "First migration must be scheduled before traffic, service startup and sending."
  }
}
run "reject_other_backup" {
  command = plan
  variables {
    release   = { ingress = "regional", host = "app", slots = { blue = "sha256:${sha256("old")}", green = "sha256:${sha256("new")}" }, database = true }
    database  = { version = "17.5", multi_az = true, instance_class = "db.t4g.medium", storage_gib = 30, backup_days = 14 }
    migration = { slot = "green", digest = sha256("migration"), at = "2030-01-10T12:30:00", prior_schema = 1, backup_id = "other-staging-primary-verified", backup_verified_at = 1894275000 }
    secrets   = { runtime = sha256("runtime"), migrator = sha256("migrator"), users = "{}" }
  }
  expect_failures = [var.migration]
}
run "reject_tampered_static" {
  command = plan
  variables {
    release = {
      ingress      = "static", host = "www"
      static_files = { "index.html" = { sha256 = sha256("different"), content_type = "text/html" } }
    }
  }
  expect_failures = [aws_s3_object.site["index.html"]]
}
run "both_slots" {
  command = plan
  variables {
    release = { ingress = "regional", host = "app", traffic = "restricted", probe_ip = "192.0.2.1", slots = { blue = "sha256:${sha256("prior")}", green = "sha256:${sha256("next")}" } }
  }
  assert {
    condition     = length(aws_ecs_service.app) == 2 && length(aws_lb_listener_rule.probe) == 2 && length(aws_wafv2_web_acl_association.regional) == 1 && length(aws_lb_listener_rule.live) == 3 && !aws_lb.app[0].internal
    error_message = "Regional cutover needs two private services, explicit probes and one protected ALB."
  }
}
run "rotation" {
  command = plan
  variables {
    release   = { ingress = "regional", host = "app", slots = { blue = "sha256:${sha256("new")}" }, database = true, secret_generation = 2 }
    database  = { version = "17.5", multi_az = true, instance_class = "db.t4g.medium", storage_gib = 30, backup_days = 14 }
    migration = { slot = "blue", digest = sha256("migration"), at = "2030-01-10T12:30:00", prior_schema = 2, rotate = true, backup_id = "alpha-staging-primary-verified", backup_verified_at = 1894275000 }
    secrets   = { runtime = sha256("next runtime"), migrator = sha256("next migrator"), users = "{}" }
  }
  assert {
    condition     = length(aws_ecs_service.app) == 0 && length(aws_scheduler_schedule.migration) == 1 && aws_secretsmanager_secret_version.application["runtime"].secret_string_wo_version == 2
    error_message = "Rotation must stop service while the new version is verified."
  }
}

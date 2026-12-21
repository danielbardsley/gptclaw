package gptclaw_test

import data.gptclaw.deny
import rego.v1

slot := "aws_ecs_task_definition.app[\"blue\"]"
db := "aws_db_instance.database[\"primary\"]"
workspace := {"working_directory": "product", "name": "alpha-staging", "auto_apply": false}
identity := {"project": "alpha", "environment": "staging", "account_id": "000000000000"}
history := {"traffic": "closed", "mail": "off", "artifact": "sha256:aa", "database": "retained"}
prior := object.union(identity, {"traffic": "closed", "mail": "off", "active": "blue", "slots": {"blue": "sha256:aa"}, "database_selected": "primary"})
review := object.union(identity, {"stage": "upgrade", "workspace": "alpha-staging", "history": history, "assets": [slot, db], "replacements": []})
service := {"address": slot, "mode": "managed", "change": {"actions": ["no-op"], "before": {"container_definitions": json.marshal([{"name": "app", "image": "build/alpha@sha256:aa"}])}}}
instance := {"type": "aws_db_instance", "name": "database", "index": "primary", "address": db, "mode": "managed", "change": {"actions": ["no-op"], "before": {"id": "alpha"}}}
plan := {
	"resource_changes": [service, instance],
	"output_changes": {"deployment": {"before": prior, "after": prior}},
	"variables": {"launch_review": {"value": review}, "release": {"value": {"traffic": "closed", "mail": "off", "active": "blue"}}},
}

fixture := {"run": {"workspace": workspace}, "plan": plan}

test_allowed if {
	count(deny) == 0 with input as fixture
}

test_inventory if {
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value.assets as [slot]
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value.replacements as [slot]
	count(deny) > 0 with input as fixture with input.plan.resource_changes as [object.union(service, {"change": {"actions": ["delete", "create"]}}), instance]
}

test_drift_incomplete_and_import if {
	count(deny) > 0 with input as fixture with input.plan.resource_drift as [{}]
	count(deny) > 0 with input as fixture with input.plan.complete as false
	count(deny) > 0 with input as fixture with input.plan.resource_changes as [object.union(service, {"change": {"importing": {"id": "a"}}}), instance]
}

test_bound_target if {
	count(deny) > 0 with input as fixture with input.run.workspace.name as "bravo-staging"
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value.stage as "foundation"
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value as null
	count(deny) > 0 with input as fixture with input.run.workspace.auto_apply as true
}

test_foundation if {
	count(deny) == 0 with input as fixture with input.run.workspace.working_directory as "foundation" with input.plan.variables.launch_review.value.stage as "foundation"
}

test_previously_active if {
	count(deny) > 0 with input as fixture with input.plan.variables.release.value.active as "green"
	count(deny) > 0 with input as fixture with input.plan.output_changes.deployment.before.traffic as "public"
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value.history.artifact as "sha256:bb"
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value.history.database as "empty"
}

test_empty_baseline if {
	count(deny) > 0 with input as fixture with input.plan.variables.launch_review.value.stage as "first"
	creates := [object.union(r, {"change": {"actions": ["create"], "before": null}}) | some r in plan.resource_changes]
	count(deny) == 0 with input as fixture with input.plan.variables.launch_review.value.stage as "first" with input.plan.resource_changes as creates with input.plan.output_changes.deployment.before as null
}

test_restore_switch if {
	copy := object.union(instance, {"index": "restore-a", "address": "aws_db_instance.database[\"restore-a\"]"})
	target := object.union(prior, {"database_selected": "restore-a"})
	scope := object.union(review, {"assets": [slot, db, copy.address], "stage": "recover", "effects": ["recovery"]})
	restored := object.union(plan, {"resource_changes": [service, instance, copy], "output_changes": {"deployment": {"before": prior, "after": target}}})
	count(deny) == 0 with input as fixture with input.plan as restored with input.plan.variables.launch_review.value as scope
	count(deny) > 0 with input as fixture with input.plan as restored with input.plan.variables.launch_review.value as scope with input.plan.variables.release.value.traffic as "public"
	count(deny) > 0 with input as fixture with input.plan as restored with input.plan.variables.launch_review.value as scope with input.plan.resource_changes as [service, instance, object.union(copy, {"change": {"actions": ["create"], "before": null}})]
	count(deny) > 0 with input as fixture with input.plan as restored with input.plan.variables.launch_review.value as scope with input.plan.variables.launch_review.value.stage as "upgrade"
}

test_missed_initialization if {
	at := "2026-12-21T07:30:00"
	next := "2026-12-21T12:30:00"
	migration := {"prior_schema": 0, "slot": "blue", "digest": "fixture", "at": next, "missed": {"request_id": "request-a", "at": at, "task_count": 0, "empty": true}}
	schedule := {"address": "aws_scheduler_schedule.job[0]", "mode": "managed", "type": "aws_scheduler_schedule", "change": {
		"actions": ["delete", "create"],
		"before": {"schedule_expression": sprintf("at(%s)", [at]), "target": [{"arn": "fixture"}]},
		"after": {"schedule_expression": sprintf("at(%s)", [next]), "target": [{"arn": "fixture"}]},
	}}
	scope := object.union(review, {"stage": "recover", "request_id": "request-b", "effects": ["migration", "recovery"], "history": object.union(history, {"at": "2026-12-21T10:00:00Z"}), "assets": [slot, db, schedule.address], "replacements": [schedule.address]})
	before := object.union(prior, {"migration_digest": migration.digest, "initialization_request": "request-a"})
	retry := {"resource_changes": [service, instance, schedule], "output_changes": {"deployment": {"before": before, "after": before}}, "variables": {"launch_review": {"value": scope}, "release": {"value": before}, "migration": {"value": migration}}}
	count(deny) == 0 with input as fixture with input.plan as retry
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.variables.migration.value.missed as null
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.variables.migration.value.missed.request_id as "request-older"
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.variables.migration.value.missed.task_count as 1
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.variables.migration.value.digest as "other"
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.variables.launch_review.value.history.at as "2026-12-21T07:31:00Z"
	modified := object.union(instance, {"change": {"actions": ["update"]}})
	changed := object.union(schedule, {"change": {"after": {"target": [{"arn": "other"}]}}})
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.resource_changes as [service, modified, schedule]
	count(deny) > 0 with input as fixture with input.plan as retry with input.plan.resource_changes as [service, instance, changed]
}

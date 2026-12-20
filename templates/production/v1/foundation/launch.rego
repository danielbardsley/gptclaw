package gptclaw

import rego.v1

# This policy runs inside HCP. No plan download or state access for GitHub.
review := input.plan.variables.launch_review.value
changes := [r | some r in input.plan.resource_changes; r.mode == "managed"]
desired := {r.address | some r in changes; r.change.actions != ["delete"]}
destructive := {r.address | some r in changes; "delete" in r.change.actions}
previous := object.get(input.plan, ["output_changes", "deployment", "before"], null)
first if review.stage == "first"
existing if review.stage in {"upgrade", "cutover", "rehearse", "recover", "withdraw", "retire"}

deny contains "Missing or invalid launch contract" if not valid_review

right_root if {
	review.stage == "foundation"
	input.run.workspace.working_directory == "foundation"
}

right_root if {
	review.stage != "foundation"
	input.run.workspace.working_directory == "product"
}

valid_review if {
	right_root
	input.run.workspace.auto_apply == false
	is_array(input.plan.resource_changes)
	is_array(review.assets)
	count(review.assets) > 0
	is_array(review.replacements)
	review.stage in {"foundation", "first", "upgrade", "cutover", "rehearse", "recover", "withdraw", "retire"}
	review.workspace == input.run.workspace.name
}

deny contains "Plan is incomplete or drifted" if {
	p := input.plan
	not clean_plan(p)
}

clean_plan(p) if {
	not p.errored
	object.get(p, "complete", true)
	count(object.get(p, "resource_drift", [])) == 0
	count(object.get(p, "deferred_changes", [])) == 0
}

deny contains "Managed inventory differs from the reviewed target" if desired != {a | some a in review.assets}
deny contains "Unreviewed destruction or replacement" if destructive != {a | some a in review.replacements}

deny contains "Unsupported resource change" if {
	some r in input.plan.resource_changes
	not valid_change(r)
}

valid_change(r) if r.mode == "data"

valid_change(r) if {
	r.mode == "managed"
	not r.previous_address
	not r.change.importing
	r.change.actions in [["no-op"], ["create"], ["update"], ["delete"], ["delete", "create"], ["create", "delete"]]
}

deny contains "First launch has existing assets" if {
	first
	some r in changes
	r.change.actions != ["create"]
}

deny contains "First launch has prior state" if {
	first
	previous != null
}

deny contains "Prior deployment does not match the observed release" if {
	existing
	not matching_history
}

matching_history if {
	previous.account_id == review.account_id
	previous.project == review.project
	previous.environment == review.environment
	previous.traffic == review.history.traffic
	previous.mail == review.history.mail
	matching_artifact
	matching_database
}

matching_artifact if {
	previous.active != null
	previous.slots[previous.active] == review.history.artifact
	some r in changes
	r.address == sprintf("aws_ecs_task_definition.app[%s]", [json.marshal(previous.active)])
	some c in json.unmarshal(r.change.before.container_definitions)
	c.name == "app"
	endswith(c.image, concat("", ["@", review.history.artifact]))
}

matching_artifact if {
	previous.active == null
	some r in changes
	r.type == "aws_s3_object"
	r.name == "site"
	concat("", ["sha256:", split(r.change.before.key, "/")[0]]) == review.history.artifact
}

has_database if {
	some r in changes
	r.type == "aws_db_instance"
	r.name == "database"
	r.change.before != null
}

matching_database if {
	has_database
	review.history.database == "retained"
}

matching_database if {
	not has_database
	review.history.database == "absent"
}

deny contains "An upgrade cannot switch slots" if {
	review.stage == "upgrade"
	previous.active != input.plan.variables.release.value.active
}

# A restore must first be verified off the serving path. The connection
# switch is a separate reviewed operation, with traffic and sending off.
recovery_window if {
	review.stage == "recover"
	"recovery" in review.effects
	input.plan.variables.release.value.traffic == "closed"
	input.plan.variables.release.value.mail == "off"
}

deny contains "A restore needs an isolated recovery window" if {
	some r in changes
	r.type == "aws_db_instance"
	r.index != "primary"
	"create" in r.change.actions
	not recovery_window
}

deny contains "A database switch requires a verified target" if {
	existing
	target := input.plan.output_changes.deployment.after.database_selected
	previous.database_selected != target
	not verified_target(target)
}

verified_target(target) if {
	recovery_window
	some r in changes
	r.type == "aws_db_instance"
	r.index == target
	r.change.before != null
	r.change.actions == ["no-op"]
}

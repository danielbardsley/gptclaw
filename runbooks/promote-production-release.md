# Promote an upgrade

Keep current traffic live while the isolated candidate passes readiness.
Use the [upgrade procedure](../.agents/skills/gptclaw-production-readiness/runbooks/promote-production-release.md) to check prior artifact identity, schema
compatibility, backup, cutover and worker ownership. Failed readiness keeps
traffic on the verified prior release.

The linked procedure ships with the [opt-in production skills](manage-project-templates.md#production-skills).
Use the product's reviewed copy and authorization for live work.

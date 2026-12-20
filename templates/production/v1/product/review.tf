# The mandatory HCP policy checks these inputs against the full plan in place.
# Local mock plans omit the contract. The policy rejects missing input remotely.
variable "launch_review" {
  type        = any
  default     = null
  description = "Public inventory and observed release scope from the protected workflow."
}

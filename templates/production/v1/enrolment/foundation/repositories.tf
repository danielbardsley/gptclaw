variable "projects" {
  description = "Ordered by the complete private inventory. Retain all previously admitted keys."
  type        = set(string)
  default     = []
  nullable    = false
  validation {
    condition     = alltrue([for id in var.projects : can(regex("^[a-z][a-z0-9]{2,11}$", id))])
    error_message = "Require distinct project identifiers."
  }
}

resource "aws_ecr_repository" "build" {
  for_each             = var.projects
  name                 = "build/${each.key}"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "AES256" }
  tags       = { Project = each.key }
  depends_on = [terraform_data.admission]
  lifecycle { prevent_destroy = true }
}

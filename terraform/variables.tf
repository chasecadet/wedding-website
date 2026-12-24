variable "project_id" {
  description = "GCP Project ID hosting Firestore and Workload Identity Federation (set via TF_VAR_project_id)."
  type        = string
}

variable "location" {
  description = "Firestore Native location (nam5 is US multi-region and Spark free-tier eligible)."
  type        = string
  default     = "nam5"
}

variable "github_repo" {
  description = "GitHub repository in 'owner/repo' format allowed to authenticate via Workload Identity Federation."
  type        = string
  default     = "chasecadet/wedding-website"

  validation {
    condition     = can(regex("^[^/]+/[^/]+$", var.github_repo))
    error_message = "github_repo must be formatted as 'owner/repo'."
  }
}

variable "tfstate_bucket" {
  description = "GCS bucket storing remote Terraform state (set via TF_VAR_tfstate_bucket)."
  type        = string
}

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.30.0, < 7.0.0"
    }
  }

  # Bucket name is supplied via `-backend-config="bucket=..."` at `terraform init`
  # so no GCP bucket or project identifiers are stored in source control.
  backend "gcs" {
    prefix = "wedding-website/terraform/state"
  }
}

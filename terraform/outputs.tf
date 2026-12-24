output "wif_provider_name" {
  description = "Full Workload Identity Provider resource name -> set as GitHub Actions variable GCP_WIF_PROVIDER."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "deploy_service_account_email" {
  description = "Deploy Service Account email -> set as GitHub Actions variable GCP_DEPLOY_SA_EMAIL."
  value       = google_service_account.github_deploy.email
}

output "firestore_database_name" {
  description = "Provisioned Firestore Native database name."
  value       = google_firestore_database.default.name
}

output "project_id" {
  description = "Target GCP Project ID."
  value       = var.project_id
}

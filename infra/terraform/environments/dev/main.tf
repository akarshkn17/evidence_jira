module "artifact_bucket" {
  source   = "../../modules/gcs_bucket"
  name     = var.artifact_bucket_name
  location = var.region
}

module "jira_mcp_service_account" {
  source       = "../../modules/service_account"
  account_id   = "sa-jira-mcp-server"
  display_name = "Jira MCP Server"
}

module "jira_client_service_account" {
  source       = "../../modules/service_account"
  account_id   = "sa-jira-client-app"
  display_name = "Jira Client App"
}

module "jira_api_token_secret" {
  source    = "../../modules/secret_manager"
  secret_id = "jira-api-token"
}

module "jira_email_secret" {
  source    = "../../modules/secret_manager"
  secret_id = "jira-email"
}

module "jira_mcp_service" {
  source          = "../../modules/cloud_run_service"
  name            = "jira-mcp-server"
  location        = var.region
  image           = var.jira_mcp_image
  service_account = module.jira_mcp_service_account.email
  ingress         = "INGRESS_TRAFFIC_INTERNAL_ONLY"
}

module "jira_client_service" {
  source          = "../../modules/cloud_run_service"
  name            = "jira-client-app"
  location        = var.region
  image           = var.jira_client_image
  service_account = module.jira_client_service_account.email
  env_vars = {
    GCS_EVIDENCE_BUCKET = module.artifact_bucket.name
  }
}

resource "google_storage_bucket_iam_member" "jira_client_artifact_writer" {
  bucket = module.artifact_bucket.name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${module.jira_client_service_account.email}"
}

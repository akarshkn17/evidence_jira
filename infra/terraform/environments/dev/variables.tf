variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "artifact_bucket_name" {
  type = string
}

variable "jira_mcp_image" {
  type = string
}

variable "jira_client_image" {
  type = string
}

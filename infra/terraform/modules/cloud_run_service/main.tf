resource "google_cloud_run_v2_service" "this" {
  name     = var.name
  location = var.location
  ingress  = var.ingress

  template {
    service_account = var.service_account
    timeout         = "${var.timeout_seconds}s"

    containers {
      image = var.image

      dynamic "env" {
        for_each = var.env_vars
        content {
          name  = env.key
          value = env.value
        }
      }
    }

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }
  }
}

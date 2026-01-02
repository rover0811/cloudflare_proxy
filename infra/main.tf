terraform {
  required_version = ">= 1.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# Cloud Run 서비스
resource "google_cloud_run_v2_service" "proxy" {
  name     = var.service_name
  location = var.region

  template {
    containers {
      image = var.image

      ports {
        container_port = 8080
      }

      env {
        name  = "PROXY_SECRET"
        value = var.proxy_secret
      }

      env {
        name  = "CF_API_KEY"
        value = var.cf_api_key
      }

      env {
        name  = "CF_EMAIL"
        value = var.cf_email
      }

      env {
        name  = "CF_ACCOUNT_ID"
        value = var.cf_account_id
      }

      env {
        name  = "CF_SUBDOMAIN"
        value = var.cf_subdomain
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
    }

    scaling {
      min_instance_count = 0
      max_instance_count = 10
    }
  }

  traffic {
    type    = "TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST"
    percent = 100
  }
}

# 공개 접근 허용 (인증은 X-Proxy-Key로 처리)
resource "google_cloud_run_v2_service_iam_member" "public" {
  project  = google_cloud_run_v2_service.proxy.project
  location = google_cloud_run_v2_service.proxy.location
  name     = google_cloud_run_v2_service.proxy.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# 출력
output "service_url" {
  description = "Cloud Run 서비스 URL"
  value       = google_cloud_run_v2_service.proxy.uri
}
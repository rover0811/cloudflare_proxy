variable "project_id" {
  description = "GCP 프로젝트 ID"
  type        = string
}

variable "region" {
  description = "배포 리전 (무료: us-central1, us-east1, us-west1)"
  type        = string
  default     = "us-central1" # 무료 tier 적용 리전
}

variable "service_name" {
  description = "Cloud Run 서비스 이름"
  type        = string
  default     = "cloudflare-proxy"
}

variable "image" {
  description = "컨테이너 이미지 URL"
  type        = string
}

# 환경 변수 (민감 정보)
variable "proxy_secret" {
  description = "프록시 인증 키"
  type        = string
  sensitive   = true
}

variable "cf_api_key" {
  description = "Cloudflare Global API Key"
  type        = string
  sensitive   = true
}

variable "cf_email" {
  description = "Cloudflare 계정 이메일"
  type        = string
}

variable "cf_account_id" {
  description = "Cloudflare Account ID"
  type        = string
}

variable "cf_subdomain" {
  description = "Cloudflare Workers 서브도메인"
  type        = string
}
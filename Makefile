.PHONY: run dev install clean test build push deploy infra-init

# .env 로드
ifneq (,$(wildcard ./.env))
    include .env
    export
endif

# === 로컬 개발 ===

# 서버 실행
run:
	uv run uvicorn server.main:app --host 0.0.0.0 --port 8000

# 개발 모드 (auto-reload)
dev:
	uv run uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload

# 의존성 설치
install:
	uv sync

# 캐시 정리
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# IP 변경 테스트 (make dev 실행 후 사용)
test:
	uv run python tests/test_ip.py

# === 배포 ===

# 배포 설정 (.env에서 로드)
GCP_PROJECT_ID ?= $(shell gcloud config get-value project)
GCP_REGION ?= us-central1  # 무료 tier: us-central1, us-east1, us-west1
IMAGE_NAME = cloudflare-proxy
REGISTRY = $(GCP_REGION)-docker.pkg.dev/$(GCP_PROJECT_ID)/$(IMAGE_NAME)

# Docker 이미지 빌드
build:
	docker build -t $(IMAGE_NAME) .

# Artifact Registry에 푸시
push: build
	docker tag $(IMAGE_NAME) $(REGISTRY)/app:latest
	docker push $(REGISTRY)/app:latest

# Terraform 초기화
infra-init:
	cd infra && terraform init

# Terraform 변수 (.env에서 자동 로드)
TF_VARS = -var="project_id=$(GCP_PROJECT_ID)" \
          -var="region=$(GCP_REGION)" \
          -var="image=$(REGISTRY)/app:latest" \
          -var="proxy_secret=$(PROXY_SECRET)" \
          -var="cf_api_key=$(CF_API_KEY)" \
          -var="cf_email=$(CF_EMAIL)" \
          -var="cf_account_id=$(CF_ACCOUNT_ID)" \
          -var="cf_subdomain=$(CF_SUBDOMAIN)"

# Cloud Run 배포
deploy:
	cd infra && terraform apply $(TF_VARS)

# 배포 계획 확인
deploy-plan:
	cd infra && terraform plan $(TF_VARS)

# 인프라 삭제
destroy:
	cd infra && terraform destroy $(TF_VARS)
from pydantic_settings import BaseSettings


class Config(BaseSettings):
    # 인증
    proxy_secret: str

    # Cloudflare API (필수)
    cf_api_key: str  # Global API Key
    cf_email: str  # Cloudflare 계정 이메일
    cf_account_id: str
    cf_subdomain: str  # Workers subdomain (xxx.workers.dev의 xxx 부분)

    # Pool 설정
    initial_worker_count: int = 1  # 시작 시 생성할 Worker 수
    max_workers: int = 10  # 최대 Worker 수
    max_requests_per_worker: int = 100_000
    draining_threshold: int = 95_000  # 이 수치 넘으면 DRAINING
    max_rps_per_worker: int = 100

    # Worker 코드 경로
    worker_code_path: str = "worker/src/worker.js"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }

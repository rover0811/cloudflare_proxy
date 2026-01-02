.PHONY: run dev install clean test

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
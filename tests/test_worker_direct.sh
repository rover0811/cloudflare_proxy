#!/bin/bash
# Worker 직접 테스트

# .env에서 설정 읽기
source .env 2>/dev/null

# Worker URL 가져오기 (서버에서)
echo "=== Getting Worker URL from server ==="
WORKER_INFO=$(curl -s -H "X-Proxy-Key: $PROXY_SECRET" http://localhost:8000/workers)
echo "Workers: $WORKER_INFO"

# Worker URL 추출 (jq 없으면 수동으로)
if command -v jq &> /dev/null; then
    WORKER_URL=$(echo $WORKER_INFO | jq -r '.workers[0].url')
else
    echo "Install jq or manually copy the worker URL"
    exit 1
fi

echo ""
echo "=== Worker URL: $WORKER_URL ==="
echo ""

echo "=== Testing Worker directly (header-based) ==="
echo "GET with X-Target-Url: https://ifconfig.me/ip"
echo ""

# Worker에 직접 요청 (헤더 기반)
curl -v --max-time 10 \
    -H "X-Target-Url: https://ifconfig.me/ip" \
    "$WORKER_URL"

echo ""
echo ""
echo "=== Testing httpbin.org ==="
curl -s --max-time 10 \
    -H "X-Target-Url: https://httpbin.org/get" \
    "$WORKER_URL" | jq .

echo ""
echo "=== Done ==="

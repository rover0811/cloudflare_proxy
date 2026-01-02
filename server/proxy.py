from abc import ABC, abstractmethod
from typing import AsyncIterator

import httpx

from .models import Worker


class ProxyClient(ABC):
    """Worker로 요청을 전달하는 클라이언트"""

    @abstractmethod
    async def forward_request(
        self,
        worker: Worker,
        target_url: str,
        method: str,
        headers: dict[str, str],
        body: bytes | None = None,
    ) -> tuple[int, dict[str, str], AsyncIterator[bytes]]:
        """
        Worker를 통해 HTTP 요청 전달

        Args:
            worker: 사용할 Worker 정보
            target_url: 대상 URL (예: https://api.example.com/path)
            method: HTTP 메서드
            headers: 요청 헤더
            body: 요청 body (선택)

        Returns:
            (status_code, response_headers, response_body_stream)

        Raises:
            ProxyError: Worker 연결 실패 또는 오류
        """
        pass


class ProxyError(Exception):
    """프록시 관련 오류"""

    def __init__(self, message: str, worker_id: str | None = None):
        super().__init__(message)
        self.worker_id = worker_id


class HttpxProxyClient(ProxyClient):
    """httpx 기반 ProxyClient 구현"""

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout

    async def forward_request(
        self,
        worker: Worker,
        target_url: str,
        method: str,
        headers: dict[str, str],
        body: bytes | None = None,
    ) -> tuple[int, dict[str, str], AsyncIterator[bytes]]:
        """
        Worker에 요청 전달 (헤더 기반)

        Worker URL로 요청을 보내고 X-Target-Url 헤더로 대상 지정
        """
        # 프록시 헤더 구성
        proxy_headers = {
            "X-Target-Url": target_url,
            **headers,
        }

        try:
            client = httpx.AsyncClient(timeout=self.timeout)
            response = await client.request(
                method=method,
                url=worker.url,
                headers=proxy_headers,
                content=body,
            )

            async def response_stream():
                try:
                    async for chunk in response.aiter_bytes():
                        yield chunk
                finally:
                    await response.aclose()
                    await client.aclose()

            # 응답 헤더를 dict로 변환 (인코딩 관련 헤더 제거)
            response_headers = {}
            for key, value in response.headers.items():
                lower_key = key.lower()
                # Content-Encoding, Content-Length 제거 (자동 압축 해제로 인해 변경됨)
                if lower_key not in ("content-encoding", "content-length", "transfer-encoding"):
                    response_headers[key] = value

            return response.status_code, response_headers, response_stream()

        except httpx.HTTPStatusError as e:
            raise ProxyError(
                f"Worker returned error: {e.response.status_code}", worker.id
            )
        except httpx.RequestError as e:
            raise ProxyError(f"Worker connection failed: {e}", worker.id)

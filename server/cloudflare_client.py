import json
from dataclasses import dataclass

import httpx


@dataclass
class CloudflareConfig:
    api_key: str  # Global API Key
    email: str  # Cloudflare 계정 이메일
    account_id: str
    subdomain: str  # Workers subdomain


class CloudflareError(Exception):
    """Cloudflare API 오류"""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class CloudflareClient:
    """Cloudflare Workers API 클라이언트"""

    BASE_URL = "https://api.cloudflare.com/client/v4"

    def __init__(self, config: CloudflareConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            headers={
                "X-Auth-Key": config.api_key,
                "X-Auth-Email": config.email,
            },
            timeout=30.0,
        )

    async def deploy_worker(self, name: str, code: str) -> str:
        """
        Worker 배포

        Args:
            name: Worker 이름 (URL에 사용됨)
            code: Worker 소스 코드 (TypeScript/JavaScript)

        Returns:
            Worker URL (https://{name}.{subdomain}.workers.dev)

        Raises:
            CloudflareError: API 호출 실패
        """
        url = f"{self.BASE_URL}/accounts/{self.config.account_id}/workers/scripts/{name}"

        metadata = {
            "main_module": "worker.js",
            "compatibility_date": "2024-01-01",
            "compatibility_flags": ["nodejs_compat"],
        }

        # multipart/form-data 형식 (ES modules는 +module 필요)
        files = {
            "metadata": (None, json.dumps(metadata), "application/json"),
            "worker.js": ("worker.js", code, "application/javascript+module"),
        }

        try:
            response = await self._client.put(url, files=files)
            response.raise_for_status()

            result = response.json()
            if not result.get("success"):
                errors = result.get("errors", [])
                raise CloudflareError(f"Deploy failed: {errors}")

            # workers.dev 서브도메인 활성화
            subdomain_url = f"{self.BASE_URL}/accounts/{self.config.account_id}/workers/scripts/{name}/subdomain"
            subdomain_response = await self._client.post(
                subdomain_url,
                json={"enabled": True},
            )
            # 실패해도 일단 진행 (이미 활성화된 경우 등)
            if not subdomain_response.is_success:
                print(f"Warning: Failed to enable subdomain for {name}: {subdomain_response.text}")

            # Worker URL 반환
            return f"https://{name}.{self.config.subdomain}.workers.dev"

        except httpx.HTTPStatusError as e:
            raise CloudflareError(
                f"Deploy failed: {e.response.text}",
                status_code=e.response.status_code,
            )
        except httpx.RequestError as e:
            raise CloudflareError(f"Request failed: {e}")

    async def delete_worker(self, name: str) -> bool:
        """
        Worker 삭제

        Args:
            name: 삭제할 Worker 이름

        Returns:
            성공 여부

        Raises:
            CloudflareError: API 호출 실패
        """
        url = f"{self.BASE_URL}/accounts/{self.config.account_id}/workers/scripts/{name}"

        try:
            response = await self._client.delete(url)

            if response.status_code == 404:
                # 이미 삭제됨
                return True

            response.raise_for_status()
            return True

        except httpx.HTTPStatusError as e:
            raise CloudflareError(
                f"Delete failed: {e.response.text}",
                status_code=e.response.status_code,
            )
        except httpx.RequestError as e:
            raise CloudflareError(f"Request failed: {e}")

    async def list_workers(self) -> list[dict]:
        """
        Worker 목록 조회

        Returns:
            Worker 정보 리스트

        Raises:
            CloudflareError: API 호출 실패
        """
        url = f"{self.BASE_URL}/accounts/{self.config.account_id}/workers/scripts"

        try:
            response = await self._client.get(url)
            response.raise_for_status()

            result = response.json()
            if not result.get("success"):
                errors = result.get("errors", [])
                raise CloudflareError(f"List failed: {errors}")

            return result.get("result", [])

        except httpx.HTTPStatusError as e:
            raise CloudflareError(
                f"List failed: {e.response.text}",
                status_code=e.response.status_code,
            )
        except httpx.RequestError as e:
            raise CloudflareError(f"Request failed: {e}")

    async def close(self):
        """클라이언트 종료"""
        await self._client.aclose()

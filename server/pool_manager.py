import asyncio
import time
import uuid
from collections import deque

from .models import Worker, WorkerStatus
from .config import Config
from .cloudflare_client import CloudflareClient


class PoolManager:
    """Worker Pool 관리자"""

    def __init__(self, config: Config, cf_client: CloudflareClient):
        self.config = config
        self.cf_client = cf_client
        self._workers: deque[Worker] = deque()
        self._lock = asyncio.Lock()
        self._worker_counter = 0
        self._worker_code: str | None = None

    async def initialize(self):
        """
        서버 시작 시 호출 - 초기 Worker 생성

        Raises:
            FileNotFoundError: Worker 코드 파일이 없을 때
            CloudflareError: Worker 배포 실패
        """
        # Worker 코드 로드
        with open(self.config.worker_code_path) as f:
            self._worker_code = f.read()

        # 초기 Worker 생성
        for _ in range(self.config.initial_worker_count):
            await self._create_worker()

    async def shutdown(self):
        """서버 종료 시 호출 - 모든 Worker 삭제"""
        async with self._lock:
            for worker in list(self._workers):
                try:
                    await self.cf_client.delete_worker(worker.id)
                except Exception:
                    # 종료 시에는 에러 무시
                    pass
            self._workers.clear()

    async def _create_worker(self) -> Worker:
        """
        새 Worker 생성 및 배포

        Returns:
            생성된 Worker

        Raises:
            CloudflareError: Worker 배포 실패
        """
        self._worker_counter += 1
        name = f"proxy-worker-{self._worker_counter}-{uuid.uuid4().hex[:8]}"

        url = await self.cf_client.deploy_worker(name, self._worker_code)

        worker = Worker(id=name, url=url)
        self._workers.append(worker)
        return worker

    async def _remove_worker(self, worker: Worker):
        """Worker 삭제"""
        await self.cf_client.delete_worker(worker.id)
        if worker in self._workers:
            self._workers.remove(worker)

    async def get_next_worker(self) -> Worker | None:
        """라운드로빈으로 ACTIVE Worker 반환"""
        async with self._lock:
            for _ in range(len(self._workers)):
                worker = self._workers[0]
                self._workers.rotate(-1)
                if worker.status == WorkerStatus.ACTIVE:
                    return worker
            return None

    async def record_request(self, worker_id: str) -> None:
        """카운트 증가, 임계값 도달 시 상태 전환"""
        async with self._lock:
            for worker in self._workers:
                if worker.id == worker_id:
                    worker.request_count += 1
                    worker.last_request_time = time.time()

                    if worker.request_count >= self.config.max_requests_per_worker:
                        worker.status = WorkerStatus.INACTIVE
                    elif worker.request_count >= self.config.draining_threshold:
                        worker.status = WorkerStatus.DRAINING
                    break

    async def check_and_scale(self):
        """스케일링 체크 - 필요시 Worker 추가/교체"""
        async with self._lock:
            active_count = sum(
                1 for w in self._workers if w.status == WorkerStatus.ACTIVE
            )

            # 모든 Worker가 DRAINING/INACTIVE면 새로 생성
            if active_count == 0 and len(self._workers) < self.config.max_workers:
                await self._create_worker()

            # INACTIVE Worker 정리
            inactive = [w for w in self._workers if w.status == WorkerStatus.INACTIVE]
            for worker in inactive:
                await self._remove_worker(worker)

    def get_all_workers(self) -> list[Worker]:
        """모든 Worker 목록 반환"""
        return list(self._workers)

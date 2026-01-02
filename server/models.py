from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import time


class WorkerStatus(Enum):
    ACTIVE = "active"
    DRAINING = "draining"  # 10만 근접, 새 요청 안 받음
    INACTIVE = "inactive"  # 10만 도달, 사용 중지


@dataclass
class Worker:
    id: str  # Cloudflare Worker 이름 (예: proxy-worker-1-abc123)
    url: str  # https://{id}.{subdomain}.workers.dev
    request_count: int = 0
    last_request_time: float = field(default_factory=time.time)
    status: WorkerStatus = WorkerStatus.ACTIVE
    created_at: float = field(default_factory=time.time)



@dataclass
class ScalingAction:
    action: str  # "none" | "scale_up" | "replace"
    reason: Optional[str] = None
    target_worker_id: Optional[str] = None


@dataclass
class ProxyRequest:
    target_host: str
    target_port: int
    method: str
    headers: dict[str, str]
    # body는 스트림으로 처리


@dataclass
class ProxyResponse:
    status_code: int
    headers: dict[str, str]
    worker_id: str
    # body는 스트림으로 처리
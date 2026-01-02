from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse, Response

from .config import Config
from .auth import Authenticator, HeaderAuthenticator
from .pool_manager import PoolManager
from .proxy import ProxyClient, HttpxProxyClient, ProxyError
from .cloudflare_client import CloudflareClient, CloudflareConfig


# ===== 의존성 =====


def get_config(request: Request) -> Config:
    return request.app.state.config


def get_authenticator(config: Config = Depends(get_config)) -> Authenticator:
    return HeaderAuthenticator(config)


def get_pool_manager(request: Request) -> PoolManager:
    return request.app.state.pool_manager


def get_proxy_client(request: Request) -> ProxyClient:
    return request.app.state.proxy_client


# ===== 앱 =====


@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 실행"""
    config = Config()

    # Cloudflare 클라이언트 초기화
    cf_client = CloudflareClient(
        CloudflareConfig(
            api_key=config.cf_api_key,
            email=config.cf_email,
            account_id=config.cf_account_id,
            subdomain=config.cf_subdomain,
        )
    )

    # Pool Manager 초기화
    pool_manager = PoolManager(config, cf_client)
    await pool_manager.initialize()  # Worker 동적 생성

    app.state.config = config
    app.state.pool_manager = pool_manager
    app.state.cf_client = cf_client
    app.state.proxy_client = HttpxProxyClient()

    yield

    # Graceful Shutdown
    await pool_manager.shutdown()  # Worker 정리
    await cf_client.close()


app = FastAPI(
    title="Cloudflare Proxy Main Server",
    description="IP Rotation Proxy using Cloudflare Workers",
    lifespan=lifespan,
)


# ===== 엔드포인트 =====


@app.api_route(
    "/proxy",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
async def proxy_request(
    request: Request,
    auth: Authenticator = Depends(get_authenticator),
    pool_manager: PoolManager = Depends(get_pool_manager),
    proxy_client: ProxyClient = Depends(get_proxy_client),
) -> Response:
    """
    프록시 요청 처리

    URL: /proxy
    Headers:
        - X-Proxy-Key: 인증 키 (필수)
        - X-Target-Url: 대상 URL (필수)

    Response: 대상 서버의 응답
    """
    # 1. 인증
    if not auth.validate(request):
        raise HTTPException(status_code=401, detail="Invalid X-Proxy-Key")

    # 2. 대상 URL 확인
    target_url = request.headers.get("X-Target-Url")
    if not target_url:
        raise HTTPException(status_code=400, detail="X-Target-Url header is required")

    # 3. Worker 선택
    worker = await pool_manager.get_next_worker()
    if not worker:
        raise HTTPException(status_code=503, detail="No available workers")

    # 4. 요청 카운트 기록
    await pool_manager.record_request(worker.id)

    # 5. 요청 헤더 구성 (프록시 관련 헤더 제외)
    forward_headers = {}
    for key, value in request.headers.items():
        lower_key = key.lower()
        if lower_key not in (
            "x-proxy-key",
            "x-target-url",
            "host",
            "connection",
            "content-length",
        ):
            forward_headers[key] = value

    # 6. 요청 body 읽기
    body = await request.body() if request.method in ("POST", "PUT", "PATCH") else None

    # 7. Worker로 전달
    try:
        status_code, response_headers, response_stream = await proxy_client.forward_request(
            worker=worker,
            target_url=target_url,
            method=request.method,
            headers=forward_headers,
            body=body,
        )
    except ProxyError as e:
        raise HTTPException(status_code=502, detail=str(e))

    # 8. 응답 헤더에 프록시 정보 추가
    response_headers["X-Proxy-Worker"] = worker.id
    response_headers["X-Proxy-Request-Count"] = str(worker.request_count)

    return StreamingResponse(
        response_stream,
        status_code=status_code,
        headers=response_headers,
    )


@app.get("/health")
async def health_check():
    """헬스체크"""
    return {"status": "ok"}


@app.get("/workers")
async def list_workers(
    request: Request,
    auth: Authenticator = Depends(get_authenticator),
    pool_manager: PoolManager = Depends(get_pool_manager),
):
    """Worker 목록 조회 (관리용)"""
    if not auth.validate(request):
        raise HTTPException(status_code=401, detail="Invalid X-Proxy-Key")

    workers = pool_manager.get_all_workers()
    return {
        "workers": [
            {
                "id": w.id,
                "url": w.url,
                "status": w.status.value,
                "request_count": w.request_count,
            }
            for w in workers
        ]
    }


@app.post("/workers/scale")
async def scale_workers(
    request: Request,
    auth: Authenticator = Depends(get_authenticator),
    pool_manager: PoolManager = Depends(get_pool_manager),
):
    """스케일링 체크 및 실행 (관리용)"""
    if not auth.validate(request):
        raise HTTPException(status_code=401, detail="Invalid X-Proxy-Key")

    await pool_manager.check_and_scale()
    return {"status": "ok", "worker_count": len(pool_manager.get_all_workers())}

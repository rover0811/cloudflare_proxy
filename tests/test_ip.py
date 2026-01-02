#!/usr/bin/env python3
"""
IP 변경 테스트 스크립트

사용법:
    1. make dev 로 서버 실행
    2. python test_ip.py
"""
import asyncio
import os

import httpx

PROXY_URL = "http://localhost:8000"
PROXY_SECRET = os.getenv("PROXY_SECRET", "")

# .env 파일에서 직접 읽기
if not PROXY_SECRET:
    try:
        with open(".env") as f:
            for line in f:
                if line.startswith("PROXY_SECRET="):
                    PROXY_SECRET = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    except FileNotFoundError:
        pass


async def get_ip_via_proxy(target_url: str) -> dict:
    """프록시를 통해 요청"""
    url = f"{PROXY_URL}/proxy"

    timeout = httpx.Timeout(10.0, connect=5.0, read=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.get(
            url,
            headers={
                "X-Proxy-Key": PROXY_SECRET,
                "X-Target-Url": target_url,
            },
        )

        worker_id = response.headers.get("X-Proxy-Worker", "unknown")
        request_count = response.headers.get("X-Proxy-Request-Count", "0")

        return {
            "status_code": response.status_code,
            "worker_id": worker_id,
            "request_count": request_count,
            "body": response.text.strip(),
            "headers": dict(response.headers),
        }


async def get_direct_ip() -> str:
    """직접 연결로 내 IP 확인"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get("https://ifconfig.me/ip")
        return response.text.strip()


async def test_ip_rotation(num_requests: int = 5):
    """IP 로테이션 테스트"""
    print("=" * 60)
    print("Cloudflare Proxy IP Rotation Test")
    print("=" * 60)

    # 1. 직접 연결 IP 확인
    print("\n[1] Direct IP (without proxy):")
    try:
        direct_ip = await get_direct_ip()
        print(f"    My IP: {direct_ip}")
    except Exception as e:
        print(f"    Error: {e}")
        direct_ip = "unknown"

    # 2. 프록시를 통한 IP 확인
    print(f"\n[2] Proxy IP Test ({num_requests} requests):")
    print("-" * 60)

    ips_seen = set()
    results = []

    for i in range(num_requests):
        try:
            result = await get_ip_via_proxy("https://ifconfig.me/ip")
            ip = result["body"]
            worker = result["worker_id"]
            count = result["request_count"]

            ips_seen.add(ip)
            results.append({
                "request": i + 1,
                "ip": ip,
                "worker": worker,
                "count": count,
            })

            print(f"    Request {i+1}: IP={ip}, Worker={worker}, Count={count}")

        except httpx.HTTPStatusError as e:
            print(f"    Request {i+1}: HTTP Error {e.response.status_code}")
            results.append({"request": i + 1, "error": f"HTTP {e.response.status_code}"})
        except Exception as e:
            import traceback
            print(f"    Request {i+1}: Error - {type(e).__name__}: {e}")
            print(f"      Traceback: {traceback.format_exc()}")
            results.append({"request": i + 1, "error": str(e)})

        # 짧은 딜레이
        await asyncio.sleep(0.5)

    # 3. 결과 요약
    print("\n" + "=" * 60)
    print("[3] Summary")
    print("=" * 60)
    print(f"    Direct IP: {direct_ip}")
    print(f"    Unique IPs via proxy: {len(ips_seen)}")
    print(f"    IPs seen: {', '.join(ips_seen) if ips_seen else 'none'}")

    # IP 변경 여부 확인
    proxy_ips = [r.get("ip") for r in results if r.get("ip")]
    if proxy_ips:
        if direct_ip not in proxy_ips:
            print("\n    [PASS] Proxy IP is different from direct IP!")
        else:
            print("\n    [WARNING] Proxy IP matches direct IP - proxy may not be working")

        if len(ips_seen) > 1:
            print("    [INFO] Multiple IPs detected - IP rotation is working")
        else:
            print("    [INFO] Single IP - all requests went through same worker")


async def test_worker_direct():
    """Worker 직접 테스트 (서버 우회)"""
    print("\n" + "=" * 60)
    print("[4] Direct Worker Test (bypass local server)")
    print("=" * 60)

    # Worker URL 가져오기
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            f"{PROXY_URL}/workers",
            headers={"X-Proxy-Key": PROXY_SECRET},
        )
        workers = response.json().get("workers", [])
        if not workers:
            print("    No workers available")
            return

        worker_url = workers[0]["url"]
        print(f"    Worker URL: {worker_url}")

        # Worker에 직접 요청
        try:
            response = await client.get(
                worker_url,
                headers={
                    "X-Target-Url": "https://ifconfig.me/ip",
                },
            )
            print(f"    Status: {response.status_code}")
            print(f"    Response: {response.text.strip()}")
        except Exception as e:
            print(f"    Error: {type(e).__name__}: {e}")


async def test_workers_list():
    """Worker 목록 확인"""
    print("\n" + "=" * 60)
    print("[5] Worker List")
    print("=" * 60)

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{PROXY_URL}/workers",
                headers={"X-Proxy-Key": PROXY_SECRET},
            )
            response.raise_for_status()
            workers = response.json()

            for w in workers.get("workers", []):
                print(f"    - {w['id']}: {w['status']} (requests: {w['request_count']})")

        except Exception as e:
            print(f"    Error: {e}")


async def test_various_requests():
    """다양한 HTTP 메서드 테스트"""
    print("\n" + "=" * 60)
    print("[6] Various HTTP Methods Test")
    print("=" * 60)

    async with httpx.AsyncClient(timeout=10.0) as client:
        # GET 테스트
        print("\n    GET https://httpbin.org/get:")
        try:
            response = await client.get(
                f"{PROXY_URL}/proxy",
                headers={
                    "X-Proxy-Key": PROXY_SECRET,
                    "X-Target-Url": "https://httpbin.org/get",
                },
            )
            data = response.json()
            print(f"      Status: {response.status_code}")
            print(f"      Origin: {data.get('origin', 'N/A')}")
        except Exception as e:
            print(f"      Error: {e}")

        # POST 테스트
        print("\n    POST https://httpbin.org/post:")
        try:
            response = await client.post(
                f"{PROXY_URL}/proxy",
                headers={
                    "X-Proxy-Key": PROXY_SECRET,
                    "X-Target-Url": "https://httpbin.org/post",
                    "Content-Type": "application/json",
                },
                json={"test": "data"},
            )
            data = response.json()
            print(f"      Status: {response.status_code}")
            print(f"      Origin: {data.get('origin', 'N/A')}")
            print(f"      Data received: {data.get('json', 'N/A')}")
        except Exception as e:
            print(f"      Error: {e}")


async def main():
    print("\nMake sure the server is running: make dev\n")

    # Health check
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            response = await client.get(f"{PROXY_URL}/health")
            if response.status_code != 200:
                print("Error: Server is not healthy")
                return
        except httpx.ConnectError:
            print("Error: Cannot connect to server. Run 'make dev' first.")
            return

    await test_worker_direct()  # Worker 직접 테스트 먼저
    await test_ip_rotation(num_requests=3)  # 프록시 테스트
    await test_various_requests()  # 다양한 메서드 테스트
    await test_workers_list()

    print("\n" + "=" * 60)
    print("Test completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())

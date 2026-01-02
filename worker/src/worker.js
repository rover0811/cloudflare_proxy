/**
 * Proxy Worker - HTTP Fetch Relay
 *
 * Headers:
 *   X-Target-Url: 대상 URL (필수)
 *
 * 모든 HTTP 메서드 지원, 요청을 그대로 전달
 */

export default {
  async fetch(request, env) {
    const targetUrl = request.headers.get("X-Target-Url");

    if (!targetUrl) {
      return new Response(
        JSON.stringify({ error: "X-Target-Url header is required" }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      );
    }

    // URL 유효성 검사
    let parsedUrl;
    try {
      parsedUrl = new URL(targetUrl);
    } catch {
      return new Response(
        JSON.stringify({ error: "Invalid target URL" }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      );
    }

    // 전달할 헤더 구성 (프록시 관련 헤더 제외)
    const forwardHeaders = new Headers();
    for (const [key, value] of request.headers.entries()) {
      const lowerKey = key.toLowerCase();
      // 프록시 전용 헤더와 hop-by-hop 헤더 제외
      if (
        lowerKey !== "x-target-url" &&
        lowerKey !== "x-proxy-key" &&
        lowerKey !== "host" &&
        lowerKey !== "connection" &&
        lowerKey !== "keep-alive" &&
        lowerKey !== "transfer-encoding"
      ) {
        forwardHeaders.set(key, value);
      }
    }

    // Host 헤더를 대상 서버로 설정
    forwardHeaders.set("Host", parsedUrl.host);

    try {
      // 대상 서버로 요청 전달
      const response = await fetch(targetUrl, {
        method: request.method,
        headers: forwardHeaders,
        body: request.body,
        redirect: "follow",
      });

      // 응답 헤더 구성 (Content-Encoding 제거 - fetch가 자동 압축 해제함)
      const responseHeaders = new Headers();
      for (const [key, value] of response.headers.entries()) {
        const lowerKey = key.toLowerCase();
        // Content-Encoding과 Content-Length는 제거 (자동 압축 해제로 인해 변경됨)
        if (lowerKey !== "content-encoding" && lowerKey !== "content-length") {
          responseHeaders.set(key, value);
        }
      }
      responseHeaders.set("X-Proxied-By", "cloudflare-worker");

      return new Response(response.body, {
        status: response.status,
        statusText: response.statusText,
        headers: responseHeaders,
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown error";
      return new Response(
        JSON.stringify({ error: "Proxy request failed", details: message }),
        { status: 502, headers: { "Content-Type": "application/json" } }
      );
    }
  },
};

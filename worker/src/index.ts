/**
 * Proxy Worker - TCP Tunneling (serverless-proxy style)
 *
 * URL Format: /h2/{hostname}/{port}
 * Example: /h2/httpbin.io/443
 *
 * Request body -> TCP socket -> Target server
 * Target response -> HTTP response body
 */

import { connect } from "cloudflare:sockets";

interface Env {
  // 필요시 인증용 시크릿 추가
  INTERNAL_SECRET?: string;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    // URL 파싱: /h2/{hostname}/{port}
    const target = parseTarget(url.pathname);
    if (!target) {
      return new Response(
        JSON.stringify({ error: "Invalid path. Use /h2/{hostname}/{port}" }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      );
    }

    // GET/HEAD는 body가 없으므로 거부
    if (request.method === "GET" || request.method === "HEAD") {
      return new Response(
        JSON.stringify({ error: "GET/HEAD not supported. Use POST with body stream." }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      );
    }

    // Body가 없으면 거부
    if (!request.body) {
      return new Response(
        JSON.stringify({ error: "Request body is required" }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      );
    }

    try {
      // TCP 소켓 생성
      const socket = connect(
        { hostname: target.hostname, port: target.port },
        { secureTransport: "off", allowHalfOpen: true }
      );

      // Request body -> Socket writable (비동기, await 안 함)
      request.body.pipeTo(socket.writable, { preventClose: true });

      // Socket readable -> Response body
      return new Response(socket.readable, {
        headers: {
          "Content-Type": "application/octet-stream",
          "Cache-Control": "no-cache",
        },
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown error";
      return new Response(
        JSON.stringify({ error: "TCP connection failed", details: message }),
        { status: 502, headers: { "Content-Type": "application/json" } }
      );
    }
  },
};

/**
 * Parse URL path to extract hostname and port
 * /h2/{hostname}/{port} -> { hostname, port }
 */
function parseTarget(pathname: string): { hostname: string; port: number } | null {
  const parts = pathname.split("/").filter(Boolean);

  // parts[0] = "h2", parts[1] = hostname, parts[2] = port
  if (parts.length < 3 || parts[0] !== "h2") {
    return null;
  }

  const hostname = parts[1];
  const port = parseInt(parts[2], 10);

  if (!hostname || isNaN(port) || port < 1 || port > 65535) {
    return null;
  }

  return { hostname, port };
}
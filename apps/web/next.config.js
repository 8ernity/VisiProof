/** @type {import('next').NextConfig} */
const apiHost = process.env.API_HOST || "127.0.0.1";
const apiPort = process.env.API_PORT || "8000";
const rawOrigin = (process.env.API_ORIGIN || `http://${apiHost}:${apiPort}`).replace(/\/$/, "");
if (!/^https?:\/\/[^/\s]+$/i.test(rawOrigin)) {
  throw new Error(`Invalid backend API_ORIGIN configuration: ${rawOrigin}`);
}
const proxyTimeoutMs = Number(process.env.NEXT_PROXY_TIMEOUT_MS || "300000");

const nextConfig = {
  reactStrictMode: true,
  experimental: {
    proxyTimeout: Number.isFinite(proxyTimeoutMs) && proxyTimeoutMs > 0 ? proxyTimeoutMs : 300000,
  },
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${rawOrigin}/api/v1/:path*`,
      },
      {
        source: "/health",
        destination: `${rawOrigin}/health`,
      },
    ];
  },
};

module.exports = nextConfig;

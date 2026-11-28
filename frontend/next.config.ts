import type { NextConfig } from "next";

// The browser only talks to this Next.js server. Requests to /api/* are proxied to the
// FastAPI backend, so no CORS setup is needed on the Python side.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/:path*` }];
  },
};

export default nextConfig;

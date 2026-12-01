/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  async rewrites() {
    // Browser calls /api/v1/* on the same domain; the server forwards them to FastAPI.
    // The internal agent API (/api/internal/*) is deliberately NOT forwarded: it is
    // reachable only on the cluster network.
    const api = process.env.INTERNAL_API_URL || "http://backend:8000";
    return [{ source: "/api/v1/:path*", destination: `${api}/api/v1/:path*` }];
  },
};
export default nextConfig;

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  async rewrites() {
    // Browser calls /api/* on the same domain; the server forwards them to FastAPI.
    const api = process.env.INTERNAL_API_URL || "http://backend:8000";
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
};
export default nextConfig;

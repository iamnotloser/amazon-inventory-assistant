import type { NextConfig } from 'next';
const backend = process.env.BACKEND_URL || 'http://127.0.0.1:18000';
const nextConfig: NextConfig = {
  output: 'standalone',
  turbopack: { root: process.cwd() },
  async rewrites() { return [{ source: '/api/:path*', destination: backend + '/api/:path*' }]; },
};
export default nextConfig;

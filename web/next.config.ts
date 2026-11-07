import type { NextConfig } from "next"

const apiUrl = process.env.GRL_API_URL ?? "http://127.0.0.1:8000"

const nextConfig: NextConfig = {
  cacheComponents: true,
  experimental: { proxyTimeout: 600_000 },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  rewrites: async () => [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }],
}

export default nextConfig

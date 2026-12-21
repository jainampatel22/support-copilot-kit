import type { NextConfig } from "next";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8301";

const nextConfig: NextConfig = {
  output: "standalone",
  agentRules: false,
  devIndicators: false,
  experimental: { agentUpgrade: false },
  async redirects() {
    // Old dashboard routes moved under /app.
    return ["sources", "audit", "evals", "drafts", "ask"].map((r) => ({
      source: `/${r}`,
      destination: `/app/${r}`,
      permanent: false,
    }));
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};

export default nextConfig;

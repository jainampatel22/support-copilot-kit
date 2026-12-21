import type { NextConfig } from "next";

// The browser always calls /api/* on this origin. Next forwards it to the FastAPI service,
// so there is no CORS and the API address is never baked into client code.
// API_URL wins; on Vercel the default is the support-copilot-kit-api project.
const apiUrl = (
  process.env.API_URL ||
  (process.env.VERCEL ? "https://support-copilot-kit-api.vercel.app" : `http://127.0.0.1:${process.env.API_PORT || "8301"}`)
).replace(/\/$/, "");

const nextConfig: NextConfig = {
  // The Docker image and the VM install use the standalone server; Vercel builds its own output.
  ...(process.env.VERCEL ? {} : { output: "standalone" as const }),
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

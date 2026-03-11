import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  output: "standalone",
  turbopack: {
    root: path.resolve(__dirname, ".."),
  },
  async rewrites() {
    return [
      {
        source: "/hero-images/:path*",
        destination: "http://localhost:8000/hero-images/:path*",
      },
    ];
  },
};

export default nextConfig;

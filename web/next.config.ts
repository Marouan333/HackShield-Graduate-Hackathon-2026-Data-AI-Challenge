import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The app lives in web/; pin the root so a stray lockfile higher up is never picked.
  turbopack: { root: path.resolve(__dirname) },
};

export default nextConfig;

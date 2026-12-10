import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  transpilePackages: ["@releasecostai/contracts", "@releasecostai/domain"],
};

export default nextConfig;

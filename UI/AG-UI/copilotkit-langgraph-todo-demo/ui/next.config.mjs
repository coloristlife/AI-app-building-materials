/** @type {import('next').NextConfig} */
const nextConfig = {
  // 见上一个 demo 踩过的坑:@copilotkit/react-core 的 v2 barrel 导出
  // 在某些情况下会跟 Next.js 的 client boundary 检测冲突。
  // 这里同样通过把 CopilotKit 的 import 收进专门的 "use client" 文件
  // (components/Providers.tsx)来规避,这一行是双保险。
  transpilePackages: ["@copilotkit/react-core", "@copilotkit/runtime"],
};

export default nextConfig;

/** @type {import('next').NextConfig} */
const nextConfig = {
  // @copilotkit/react-core/v2 的 dist/v2/index.mjs 用 "export *" 重新导出所有
  // hooks/组件,而其中一部分文件标了 "use client"。Next.js(尤其是 Webpack 编译器)
  // 目前不支持在 client boundary 里出现 "export *",会直接报错:
  //   Error: It's currently unsupported to use "export *" in a client boundary.
  // transpilePackages 让 Next 用自己的编译器重新处理这个包的源码(而不是把它当
  // 已经打包好的黑盒外部模块引入),这样它能正确识别每个具体的具名导出,从而绕开
  // 这个限制。这是目前社区对这一类"第三方库 barrel export + use client"报错
  // 最常见、最稳妥的解法。
  transpilePackages: ["@copilotkit/react-core", "@copilotkit/runtime"],
};

export default nextConfig;

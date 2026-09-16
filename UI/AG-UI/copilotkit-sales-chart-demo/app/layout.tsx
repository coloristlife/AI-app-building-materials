import type { ReactNode } from "react";
import { Providers } from "@/components/Providers";
import "@copilotkit/react-core/v2/styles.css";
import "./globals.css";

export const metadata = {
  title: "CopilotKit Generative UI Demo",
};

// 注意:这里不直接 import "@copilotkit/react-core/v2" 里的 CopilotKit。
// layout.tsx 是 Server Component(要保留 export const metadata 就必须是),
// 而 @copilotkit/react-core/v2 的打包方式在"从 Server Component 直接
// import"时会触发 "export * in a client boundary" 报错。
// 改成 import 我们自己写的、已经标了 "use client" 的 Providers 组件,
// 真正的 CopilotKit import 发生在 components/Providers.tsx 里面,
// 那里已经在 client 边界内部,就不会触发这个限制。
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh">
      <body>
        {/* runtimeUrl 和后端 route.ts 里的 basePath 必须一致。
            后端用的是 single-route 模式,<CopilotKit> 默认就是这个模式,
            所以这里不需要额外传 useSingleEndpoint。 */}
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

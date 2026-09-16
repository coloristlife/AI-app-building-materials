"use client";

import type { ReactNode } from "react";
import { CopilotKit } from "@copilotkit/react-core/v2";

/**
 * 关键点:这个文件本身就是 "use client"。
 *
 * @copilotkit/react-core/v2 打包出来的 dist/v2/index.mjs 用 "export *"
 * 把所有 hooks/组件重新导出,里面有些文件又标了 "use client"。
 * Next.js 只有在"从 Server Component 跨界导入一个 client boundary 模块"时,
 * 才需要静态分析出每个具名导出、生成跨界引用清单——这一步做不到
 * "export *" 就会直接报错(export * in a client boundary)。
 *
 * 如果这个 import 发生在一个已经是 "use client" 的文件里,就不存在
 * "从 Server 跨到 Client" 这件事,Next 不需要生成那份清单,于是这个
 * 报错就不会触发。这是社区(wagmi/chakra-ui 等库遇到同样问题时)公认的
 * 修复方式:把第三方库的 import 都挪到你自己写的、显式标了 "use client"
 * 的文件里,不要让 Server Component(比如 app/layout.tsx)直接 import 它。
 */
export function Providers({ children }: { children: ReactNode }) {
  return <CopilotKit runtimeUrl="/api/copilotkit">{children}</CopilotKit>;
}

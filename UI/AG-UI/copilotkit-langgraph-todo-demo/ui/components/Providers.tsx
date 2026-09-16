"use client";

import type { ReactNode } from "react";
import { CopilotKit } from "@copilotkit/react-core/v2";

// 跟上一个 demo 同样的原因:CopilotKit 用了 React Context,
// Context Provider 必须活在一个 "use client" 文件里,
// 这也顺带避开了 @copilotkit/react-core 打包的 "export *" 限制。
export function Providers({ children }: { children: ReactNode }) {
  return (
    <CopilotKit runtimeUrl="/api/copilotkit">{children}</CopilotKit>
  );
}

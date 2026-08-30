// 轻量 className 合并：过滤假值后用空格连接，避免引入 clsx/tailwind-merge 依赖。
export function cn(...inputs: Array<string | false | null | undefined>): string {
  return inputs.filter(Boolean).join(" ");
}

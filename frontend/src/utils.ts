/** 通用工具函数 */

/** 金额格式化：1234.5 -> "1,234.50" */
export const fmt = (n: number) =>
  n.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** 本地时区的今天（修复一期 toISOString 的 UTC 偏移问题） */
export function localToday(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate()
  ).padStart(2, "0")}`;
}

/** 当前月份 YYYY-MM（本地时区） */
export const currentMonth = () => localToday().slice(0, 7);

/** 月份加减：shiftMonth("2026-07", -1) -> "2026-06" */
export function shiftMonth(month: string, delta: number): string {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

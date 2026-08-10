/**
 * 账户更新合并（八期修复 P2）
 * 与后端 AccountUpdate(exclude_unset=True) 语义一致：
 * - 非信用卡：statement_day / payment_day 强制清空（避免脏数据）。
 * - 信用卡：字段若显式传入（含 null = 清空）则采用传入值；未传入则保留原值。
 * 抽成纯函数便于单测（IndexedDB 不在 Node 环境下，合并逻辑可独立验证）。
 */
import type { Account } from "../types";
import type { AccountUpdateInput } from "./financeRepository";

export function applyAccountUpdate(existing: Account, data: AccountUpdateInput): Account {
  const isCredit = (data.type ?? existing.type) === "信用卡";
  const next: Account = { ...existing, ...data };
  if (!isCredit) {
    next.statement_day = null;
    next.payment_day = null;
  } else {
    // 仅当字段显式出现在 data 中才覆盖；null 表示清空，undefined 表示不传。
    if ("statement_day" in data) next.statement_day = data.statement_day ?? null;
    if ("payment_day" in data) next.payment_day = data.payment_day ?? null;
  }
  return next;
}

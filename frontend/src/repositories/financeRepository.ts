/**
 * 数据访问层统一接口（八期 T3）
 *
 * 桌面走 httpFinanceRepository（包装现有 api，零业务改动）；
 * 移动走 localFinanceRepository（IndexedDB 本地存储）。
 * 选择逻辑由 appMode 决定，桌面壳 App.tsx 仍直接使用 api，不依赖本仓库，确保桌面不被破坏。
 */
import type {
  Account,
  AccountInput,
  Bill,
  BillFilter,
  BillInput,
  BillPage,
  CategoryInfo,
  Statistics,
} from "../types";

/** 账户更新载荷（与后端 AccountUpdate 对应，字段可部分更新） */
export type AccountUpdateInput = Partial<
  Pick<
    Account,
    "name" | "type" | "opening_balance" | "sort" | "active" | "statement_day" | "payment_day"
  >
>;

/** 同步包（JSON 格式，字段与后端 Sync Package v1 一致，便于桌面↔手机互通） */
export interface BackupData {
  version: number;
  exported_at: string;
  device_id: string;
  accounts: Account[];
  bills: Bill[];
  transfers: unknown[];
  recurring_rules: unknown[];
  templates: unknown[];
  categories?: CategoryInfo[];
}

export interface FinanceRepository {
  // ---------- 账户 ----------
  getAccounts(includeInactive?: boolean): Promise<Account[]>;
  createAccount(data: AccountInput): Promise<Account>;
  updateAccount(id: number, data: AccountUpdateInput): Promise<Account>;
  deleteAccount(id: number): Promise<{ result: "deactivated" | "deleted" }>;

  // ---------- 账单 ----------
  getBills(filter?: BillFilter): Promise<BillPage>;
  createBill(bill: BillInput): Promise<Bill>;
  updateBill(id: number, bill: BillInput): Promise<Bill>;
  deleteBill(id: number): Promise<void>;

  // ---------- 统计 / 分类 ----------
  getStatistics(): Promise<Statistics>;
  getCategories(includeInactive?: boolean): Promise<CategoryInfo[]>;

  // ---------- 备份 / 恢复（JSON 文件） ----------
  exportData(): Promise<BackupData>;
  importData(data: BackupData): Promise<void>;
  /** 清空本地全部数据（仅移动本地仓库实现；桌面不支持） */
  clearAll(): Promise<void>;
}

import { getHttpRepo } from "./httpFinanceRepository";
import { getLocalRepo } from "./localFinanceRepository";
import { getAppMode } from "../appMode";

let repo: FinanceRepository | null = null;

/** 按运行模式返回对应仓库（单例） */
export function getRepository(): FinanceRepository {
  if (!repo) {
    repo = getAppMode() === "mobile" ? getLocalRepo() : getHttpRepo();
  }
  return repo;
}

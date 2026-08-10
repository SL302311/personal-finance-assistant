/**
 * 桌面 HTTP 仓库（八期 T3）
 * 直接委托现有 api（后端 FastAPI）。移动模式不会使用本实现。
 */
import { api } from "../api";
import type { AccountInput, BillFilter, BillInput } from "../types";
import type { AccountUpdateInput, BackupData, FinanceRepository } from "./financeRepository";

class HttpFinanceRepository implements FinanceRepository {
  getAccounts(includeInactive = false) {
    return api.getAccounts(includeInactive);
  }
  createAccount(data: AccountInput) {
    return api.createAccount(data);
  }
  updateAccount(id: number, data: AccountUpdateInput) {
    // api.updateAccount 的入参类型与 AccountUpdateInput 兼容，这里做窄化转换
    return api.updateAccount(id, data as Parameters<typeof api.updateAccount>[1]);
  }
  deleteAccount(id: number) {
    return api.deleteAccount(id);
  }
  getBills(filter: BillFilter = {}) {
    return api.getBills(filter);
  }
  createBill(bill: BillInput) {
    return api.createBill(bill);
  }
  updateBill(id: number, bill: BillInput) {
    return api.updateBill(id, bill);
  }
  deleteBill(id: number) {
    return api.deleteBill(id);
  }
  getStatistics() {
    return api.getStatistics();
  }
  getCategories(includeInactive = false) {
    return api.getCategories(includeInactive);
  }

  /** 组装与本地仓库一致的 JSON 备份（桌面用现有接口聚合） */
  async exportData(): Promise<BackupData> {
    const [accounts, bills, transfers, recurring, templates] = await Promise.all([
      api.getAccounts(true),
      api.getBills({ page: 1, page_size: 1_000_000 }),
      api.getTransfers(),
      api.getRecurringRules(),
      api.getTemplates(true),
    ]);
    return {
      version: 1,
      exported_at: new Date().toISOString(),
      device_id: "desktop-http",
      accounts,
      bills: bills.items,
      transfers,
      recurring_rules: recurring,
      templates,
    };
  }

  /** 桌面模式回灌由设置页 /restore 文件完成，这里不实现 JSON 回灌 */
  async importData(_data: BackupData): Promise<void> {
    throw new Error("桌面模式不支持 JSON 导入，请使用「设置 → 备份 / 恢复」");
  }

  async clearAll(): Promise<void> {
    throw new Error("桌面模式不支持清空，请使用「设置 → 备份 / 恢复」");
  }
}

let _http: HttpFinanceRepository | null = null;

export function getHttpRepo(): FinanceRepository {
  if (!_http) _http = new HttpFinanceRepository();
  return _http;
}

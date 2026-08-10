/** 后端 API 封装（四期） */
import type {
  AboutInfo,
  Account,
  AccountInput,
  AutoRule,
  AutoRuleInput,
  BackupItem,
  BackupResult,
  Bill,
  BillFilter,
  BillInput,
  BillPage,
  BillTemplate,
  BillTemplateInput,
  BudgetOverview,
  CategoryInfo,
  CategoryType,
  ImportResult,
  MonthlyReport,
  NetWorthSnapshot,
  OperationLog,
  RecurringInput,
  RecurringRule,
  RunDueResult,
  Statistics,
  Transfer,
  TransferInput,
  UpdateCheckResult,
} from "./types";

const BASE = "/api";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, options);
  if (!res.ok) {
    let msg = `请求失败 ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") msg = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

function qs(params: Record<string, unknown>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const api = {
  // ---------- 账单 ----------
  getBills: (filter: BillFilter = {}) =>
    request<BillPage>(`/bills${qs(filter as Record<string, unknown>)}`),
  getBill: (id: number) => request<Bill>(`/bills/${id}`),
  createBill: (bill: BillInput) => request<Bill>("/bills", json("POST", bill)),
  updateBill: (id: number, bill: BillInput) =>
    request<Bill>(`/bills/${id}`, json("PUT", bill)),
  deleteBill: (id: number) => request<void>(`/bills/${id}`, { method: "DELETE" }),
  batchDeleteBills: (ids: number[]) =>
    request<{ deleted: number }>("/bills/batch-delete", json("POST", { ids })),

  // ---------- 分类 ----------
  getCategories: (includeInactive = false) =>
    request<CategoryInfo[]>(`/categories${qs({ include_inactive: includeInactive })}`),
  createCategory: (data: { name: string; type: CategoryType; icon: string; sort?: number }) =>
    request<CategoryInfo>("/categories", json("POST", data)),
  updateCategory: (id: number, data: Partial<Pick<CategoryInfo, "name" | "icon" | "sort" | "active">>) =>
    request<CategoryInfo>(`/categories/${id}`, json("PUT", data)),
  deleteCategory: (id: number) =>
    request<{ result: "deactivated" | "deleted" }>(`/categories/${id}`, { method: "DELETE" }),

  // ---------- 预算 ----------
  getBudgets: (month: string) => request<BudgetOverview>(`/budgets${qs({ month })}`),
  setBudget: (data: { month: string; category: string | null; amount: number }) =>
    request<BudgetOverview>("/budgets", json("POST", data)),

  // ---------- 统计 / 报表 ----------
  getStatistics: () => request<Statistics>("/statistics"),
  getMonthlyReport: (month: string) =>
    request<MonthlyReport>(`/reports/monthly${qs({ month })}`),

  // ---------- 账户（三期） ----------
  getAccounts: (includeInactive = false) =>
    request<Account[]>(`/accounts${qs({ include_inactive: includeInactive })}`),
  createAccount: (data: AccountInput) => request<Account>("/accounts", json("POST", data)),
  updateAccount: (
    id: number,
    data: Partial<Pick<Account, "name" | "type" | "opening_balance" | "sort" | "active" | "statement_day" | "payment_day">>,
  ) => request<Account>(`/accounts/${id}`, json("PUT", data)),
  deleteAccount: (id: number) =>
    request<{ result: "deactivated" | "deleted" }>(`/accounts/${id}`, { method: "DELETE" }),

  // ---------- 转账（三期） ----------
  getTransfers: (params: { start?: string; end?: string; account_id?: number } = {}) =>
    request<Transfer[]>(`/transfers${qs(params)}`),
  createTransfer: (data: TransferInput) => request<Transfer>("/transfers", json("POST", data)),
  deleteTransfer: (id: number) => request<void>(`/transfers/${id}`, { method: "DELETE" }),

  // ---------- 周期账单（三期） ----------
  getRecurringRules: () => request<RecurringRule[]>("/recurring-rules"),
  createRecurringRule: (data: RecurringInput) =>
    request<RecurringRule>("/recurring-rules", json("POST", data)),
  updateRecurringRule: (id: number, data: Partial<RecurringInput> & { active?: boolean }) =>
    request<RecurringRule>(`/recurring-rules/${id}`, json("PUT", data)),
  deleteRecurringRule: (id: number) =>
    request<{ result: string }>(`/recurring-rules/${id}`, { method: "DELETE" }),
  runDueRecurring: () => request<RunDueResult>("/recurring-rules/run-due", { method: "POST" }),

  // ---------- CSV ----------
  exportCsvUrl: (filter: BillFilter = {}) =>
    `${BASE}/export/csv${qs(filter as Record<string, unknown>)}`,
  importCsv: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<ImportResult>("/import/csv", { method: "POST", body: form });
  },

  // ---------- 四期：常用模板 ----------
  getTemplates: (includeInactive = false, accountId?: number | null) =>
    request<BillTemplate[]>(`/templates${qs({ include_inactive: includeInactive, account_id: accountId ?? "" })}`),
  createTemplate: (data: BillTemplateInput) => request<BillTemplate>("/templates", json("POST", data)),
  updateTemplate: (id: number, data: Partial<BillTemplateInput> & { active?: boolean }) =>
    request<BillTemplate>(`/templates/${id}`, json("PUT", data)),
  deleteTemplate: (id: number) =>
    request<{ result: string }>(`/templates/${id}`, { method: "DELETE" }),
  createBillFromTemplate: (id: number, data: { date?: string; note?: string; account_id?: number | null }) =>
    request<Bill>(`/templates/${id}/create-bill`, json("POST", data)),

  // ---------- 四期：自动分类规则 ----------
  getAutoRules: (includeInactive = false) =>
    request<AutoRule[]>(`/auto-rules${qs({ include_inactive: includeInactive })}`),
  createAutoRule: (data: AutoRuleInput) => request<AutoRule>("/auto-rules", json("POST", data)),
  updateAutoRule: (id: number, data: Partial<AutoRuleInput> & { active?: boolean }) =>
    request<AutoRule>(`/auto-rules/${id}`, json("PUT", data)),
  deleteAutoRule: (id: number) =>
    request<{ result: string }>(`/auto-rules/${id}`, { method: "DELETE" }),
  previewAutoRules: (ruleId?: number | null, unreviewedOnly = false) =>
    request<Array<{ rule_id: number | null; rule_name: string | null; matched: Bill[]; total_matched: number }>>(
      "/auto-rules/preview",
      json("POST", { rule_id: ruleId ?? null, unreviewed_only: unreviewedOnly }),
    ),
  applyAutoRules: (ruleId?: number | null) =>
    request<{ updated: number; details: string[] }>(
      "/auto-rules/apply",
      json("POST", { rule_id: ruleId ?? null }),
    ),

  // ---------- 四期：批量编辑 / 复制 ----------
  batchUpdateBills: (data: {
    ids: number[];
    category?: string | null;
    account_id?: number | null;
    date?: string | null;
    note?: string | null;
    reviewed?: boolean | null;
  }) => request<{ updated: number }>("/bills/batch-update", json("POST", data)),
  batchDuplicateBills: (
    ids: number[],
    reviewed = true,
    targetAccountId?: number | null,
    targetDate?: string | null,
  ) =>
    request<{ created: number }>(
      "/bills/batch-duplicate",
      json("POST", { ids, reviewed, target_account_id: targetAccountId ?? null, target_date: targetDate ?? null }),
    ),

  // ---------- 四期：操作日志 / 回滚 ----------
  getOperationLogs: () => request<OperationLog[]>("/operation-logs"),
  rollbackOperation: (id: number) =>
    request<{ result: string }>(`/operation-logs/${id}/rollback`, { method: "POST" }),

  // ---------- 六期：备份 / 恢复 / 关于 / 更新 ----------
  createBackup: () => request<BackupResult>("/backup", { method: "POST" }),
  getBackups: () => request<{ items: BackupItem[] }>("/backups"),
  restoreFromFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ ok: boolean }>("/restore", {
      method: "POST",
      body: form,
    });
  },
  getAbout: () => request<AboutInfo>("/about"),
  checkUpdate: () => request<UpdateCheckResult>("/check-update"),

  // ---------- 九期：同步包 ----------
  syncExport: () => request<Record<string, unknown>>("/sync/export"),
  syncImport: (pkg: unknown) =>
    request<{ imported: number; updated: number; skipped: number }>("/sync/import", json("POST", pkg)),

  // ---------- 十期：同步预览 ----------
  syncPreview: (pkg: unknown) =>
    request<{ imported: number; updated: number; skipped: number }>("/sync/preview", json("POST", pkg)),

  // ---------- 九期：智能导入 ----------
  parseImportFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ candidates: unknown[]; total: number }>("/import/parse", { method: "POST", body: form });
  },
  confirmImport: (candidates: unknown[]) =>
    request<{ imported: number; errors: string[] }>("/import/confirm", json("POST", candidates)),

  // ---------- 九期：净资产快照 ----------
  takeNetWorthSnapshot: () =>
    request<{ generated: boolean; date: string; id: number }>("/net-worth/snapshot", { method: "POST" }),
  getNetWorthSnapshots: (limit = 30) =>
    request<NetWorthSnapshot[]>(`/net-worth/snapshots${qs({ limit })}`),
};

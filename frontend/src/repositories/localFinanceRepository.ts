/**
 * 移动本地仓库（八期 T3）
 * 基于 IndexedDB 的零原生依赖实现。仅覆盖移动页所需核心方法：
 * 账户 / 账单 CRUD、统计摘要（前端计算）、分类默认值、JSON 备份导出/导入。
 *
 * 注意：
 * - 余额由 opening_balance + 账单流水实时计算（无转账存储）。
 * - 信用卡还款状态为基础近似：以「当前欠款」作为本期应还，未追踪转账还款入账；
 *   权威数字以桌面端为准。本实现用于移动原型验证，非精确财务引擎。
 */
import type {
  Account,
  AccountInput,
  Bill,
  BillFilter,
  BillInput,
  BillPage,
  CategoryInfo,
  CreditCardStatus,
  Statistics,
} from "../types";
import type { AccountUpdateInput, BackupData, FinanceRepository } from "./financeRepository";
import { applyAccountUpdate } from "./accountMerge";

const DB_NAME = "personal-finance-mobile";
const DB_VERSION = 1;
const STORE_ACCOUNTS = "accounts";
const STORE_BILLS = "bills";

// ---------- IndexedDB 基础封装 ----------

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_ACCOUNTS)) {
        db.createObjectStore(STORE_ACCOUNTS, { keyPath: "id", autoIncrement: true });
      }
      if (!db.objectStoreNames.contains(STORE_BILLS)) {
        db.createObjectStore(STORE_BILLS, { keyPath: "id", autoIncrement: true });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function run<T>(
  store: string,
  mode: IDBTransactionMode,
  fn: (s: IDBObjectStore) => IDBRequest,
): Promise<T> {
  return openDB().then(
    (db) =>
      new Promise<T>((resolve, reject) => {
        const t = db.transaction(store, mode);
        const req = fn(t.objectStore(store));
        req.onsuccess = () => resolve(req.result as T);
        req.onerror = () => reject(req.error);
        t.oncomplete = () => db.close();
      }),
  );
}

function getAll<T>(store: string): Promise<T[]> {
  return run<T[]>(store, "readonly", (s) => s.getAll() as IDBRequest<T[]>);
}
function getOne<T>(store: string, key: IDBValidKey): Promise<T | undefined> {
  return run<T | undefined>(store, "readonly", (s) => s.get(key) as IDBRequest<T | undefined>);
}
function putOne<T>(store: string, value: T): Promise<IDBValidKey> {
  return run<IDBValidKey>(store, "readwrite", (s) => s.put(value as unknown as object) as IDBRequest<IDBValidKey>);
}
function delOne(store: string, key: IDBValidKey): Promise<void> {
  return run<undefined>(store, "readwrite", (s) => s.delete(key) as IDBRequest<undefined>).then(
    () => undefined,
  );
}
function clearStore(store: string): Promise<void> {
  return run<undefined>(store, "readwrite", (s) => s.clear() as IDBRequest<undefined>).then(
    () => undefined,
  );
}

// ---------- 工具 ----------

const round2 = (n: number) => Math.round((n + Number.EPSILON) * 100) / 100;

function makeUuid(): string {
  const cryptoApi = globalThis.crypto;
  if (typeof cryptoApi?.randomUUID === "function") {
    return cryptoApi.randomUUID();
  }
  if (typeof cryptoApi?.getRandomValues === "function") {
    const bytes = new Uint8Array(16);
    cryptoApi.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = [...bytes].map((b) => b.toString(16).padStart(2, "0"));
    return `${hex.slice(0, 4).join("")}-${hex.slice(4, 6).join("")}-${hex.slice(6, 8).join("")}-${hex.slice(8, 10).join("")}-${hex.slice(10, 16).join("")}`;
  }
  return `local-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

function fmtISO(d: Date): string {
  const y = d.getFullYear();
  const m = `${d.getMonth() + 1}`.padStart(2, "0");
  const day = `${d.getDate()}`.padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function toDate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function dayDiff(a: string, b: string): number {
  const ms = toDate(a).getTime() - toDate(b).getTime();
  return Math.round(ms / 86_400_000);
}

/** 重算各账户余额（opening + 收入 - 支出） */
function recomputeBalances(accounts: Account[], bills: Bill[]): Account[] {
  return accounts.map((a) => {
    let bal = a.opening_balance;
    for (const b of bills) {
      if (b.account_id !== a.id) continue;
      bal += b.type === "收入" ? b.amount : -b.amount;
    }
    return { ...a, balance: round2(bal) };
  });
}

/** 信用卡还款状态（近似） */
function creditCardStatus(a: Account, todayISO: string): CreditCardStatus {
  const sd = a.statement_day;
  const pd = a.payment_day;
  const debt = Math.max(0, round2(-a.balance));
  const due_amount = debt; // 近似：当前欠款作为本期应还
  const paid_amount = 0;
  const remaining = Math.max(0, round2(due_amount - paid_amount));

  let status: CreditCardStatus["status"] = "unconfigured";
  let due_date: string | null = null;
  let overdue_days: number | null = null;
  let days_to_payment: number | null = null;

  if (sd && pd) {
    const due = paymentDueDate(todayISO, sd, pd);
    due_date = due;
    if (remaining <= 0) status = "paid";
    else if (due > todayISO) {
      status = "not_due";
      days_to_payment = dayDiff(due, todayISO);
    } else if (due === todayISO) {
      status = "due_today";
      days_to_payment = 0;
    } else {
      status = "overdue";
      overdue_days = dayDiff(todayISO, due);
    }
  }

  return {
    id: a.id,
    name: a.name,
    debt,
    statement_day: sd ?? null,
    payment_day: pd ?? null,
    due_amount,
    paid_amount,
    remaining,
    status,
    due_date,
    overdue_days,
    days_to_payment,
  };
}

/** 与后端 _payment_due_date 一致：还款日锚定账单周期 */
function paymentDueDate(todayISO: string, sd: number, pd: number): string {
  const today = toDate(todayISO);
  // 当期账单日
  let stmtYear = today.getFullYear();
  let stmtMonth = today.getMonth();
  if (today.getDate() < sd) {
    stmtMonth -= 1;
    if (stmtMonth < 0) {
      stmtMonth = 11;
      stmtYear -= 1;
    }
  }
  const stmt = new Date(stmtYear, stmtMonth, sd);
  // 还款日
  if (pd >= sd) {
    return fmtISO(new Date(stmt.getFullYear(), stmt.getMonth(), pd));
  }
  let dueYear = stmt.getFullYear();
  let dueMonth = stmt.getMonth() + 1;
  if (dueMonth > 11) {
    dueMonth = 0;
    dueYear += 1;
  }
  return fmtISO(new Date(dueYear, dueMonth, pd));
}

/** 移动端默认分类（与桌面内置分类对齐，供随手记账选择） */
const DEFAULT_CATEGORIES: CategoryInfo[] = [
  { id: 1, name: "餐饮", type: "支出", icon: "🍜", sort: 1, active: true, builtin: true },
  { id: 2, name: "交通", type: "支出", icon: "🚌", sort: 2, active: true, builtin: true },
  { id: 3, name: "购物", type: "支出", icon: "🛍️", sort: 3, active: true, builtin: true },
  { id: 4, name: "居住", type: "支出", icon: "🏠", sort: 4, active: true, builtin: true },
  { id: 5, name: "娱乐", type: "支出", icon: "🎮", sort: 5, active: true, builtin: true },
  { id: 6, name: "医疗", type: "支出", icon: "💊", sort: 6, active: true, builtin: true },
  { id: 7, name: "其他", type: "支出", icon: "📦", sort: 8, active: true, builtin: true },
  { id: 8, name: "工资", type: "收入", icon: "💰", sort: 1, active: true, builtin: true },
  { id: 9, name: "奖金", type: "收入", icon: "🎁", sort: 2, active: true, builtin: true },
  { id: 10, name: "理财", type: "收入", icon: "📈", sort: 3, active: true, builtin: true },
  { id: 11, name: "其他", type: "收入", icon: "📦", sort: 4, active: true, builtin: true },
];

// ---------- 统计计算 ----------

function computeStatistics(accounts: Account[], bills: Bill[]): Statistics {
  const today = fmtISO(new Date());
  const ym = today.slice(0, 7);

  let today_expense = 0;
  let month_expense = 0;
  let month_income = 0;
  let total_income = 0;
  let total_expense = 0;

  const monthCats = new Map<string, number>();
  const trend: { month: string; expense: number; income: number }[] = [];

  for (const b of bills) {
    const amt = b.amount;
    if (b.type === "收入") {
      total_income += amt;
      if (b.date.slice(0, 7) === ym) month_income += amt;
    } else {
      total_expense += amt;
      if (b.date.slice(0, 7) === ym) {
        month_expense += amt;
        monthCats.set(b.category, round2((monthCats.get(b.category) ?? 0) + amt));
      }
      if (b.date === today) today_expense += amt;
    }
  }

  // 近 6 个月趋势
  for (let i = 5; i >= 0; i--) {
    const d = new Date();
    d.setMonth(d.getMonth() - i);
    const key = fmtISO(new Date(d.getFullYear(), d.getMonth(), 1)).slice(0, 7);
    let me = 0;
    let mi = 0;
    for (const b of bills) {
      if (b.date.slice(0, 7) !== key) continue;
      if (b.type === "收入") mi += b.amount;
      else me += b.amount;
    }
    trend.push({ month: key, expense: round2(me), income: round2(mi) });
  }

  const balanced = recomputeBalances(accounts, bills);
  const balance = round2(total_income - total_expense);
  const total_assets = round2(balanced.reduce((s, a) => s + a.balance, 0));
  const credit_debt = round2(
    balanced.filter((a) => a.type === "信用卡" && a.balance < 0).reduce((s, a) => s - a.balance, 0),
  );
  const credit_cards = balanced
    .filter((a) => a.type === "信用卡")
    .map((a) => creditCardStatus(a, today));

  const category_stats = [...monthCats.entries()]
    .map(([category, amount]) => ({ category, amount: round2(amount) }))
    .sort((x, y) => y.amount - x.amount);

  return {
    today_expense: round2(today_expense),
    month_expense: round2(month_expense),
    month_income: round2(month_income),
    total_income: round2(total_income),
    total_expense: round2(total_expense),
    balance,
    total_assets,
    credit_debt,
    accounts: balanced,
    credit_cards,
    monthly_trend: trend,
    category_stats,
  };
}

// ---------- 仓库实现 ----------

class LocalFinanceRepository implements FinanceRepository {
  async getAccounts(includeInactive = false): Promise<Account[]> {
    const raw = await getAll<Account>(STORE_ACCOUNTS);
    const bills = await getAll<Bill>(STORE_BILLS);
    const balanced = recomputeBalances(raw, bills);
    return includeInactive ? balanced : balanced.filter((a) => a.active);
  }

  async createAccount(data: AccountInput): Promise<Account> {
    const now = new Date().toISOString();
    const acc: Omit<Account, "id"> & { balance: number } = {
      uuid: makeUuid(),
      name: data.name.trim(),
      type: data.type,
      opening_balance: round2(data.opening_balance || 0),
      sort: data.sort ?? 0,
      active: true,
      statement_day: data.statement_day ?? null,
      payment_day: data.payment_day ?? null,
      balance: round2(data.opening_balance || 0),
      created_at: now,
      updated_at: now,
    };
    const key = await putOne(STORE_ACCOUNTS, acc as unknown as Account);
    const stored = await getOne<Account>(STORE_ACCOUNTS, key);
    return stored as Account;
  }

  async updateAccount(id: number, data: AccountUpdateInput): Promise<Account> {
    const existing = await getOne<Account>(STORE_ACCOUNTS, id);
    if (!existing) throw new Error("账户不存在");
    // 八期修复 P2：用纯函数统一合并语义（显式 null 可清空，非信用卡强制清空）
    const next = { ...applyAccountUpdate(existing, data), updated_at: new Date().toISOString() };
    await putOne(STORE_ACCOUNTS, next);
    return next;
  }

  async deleteAccount(id: number): Promise<{ result: "deactivated" | "deleted" }> {
    const bills = await getAll<Bill>(STORE_BILLS);
    const referenced = bills.some((b) => b.account_id === id);
    if (referenced) {
      const existing = await getOne<Account>(STORE_ACCOUNTS, id);
      if (existing) {
        await putOne(STORE_ACCOUNTS, { ...existing, active: false, updated_at: new Date().toISOString() });
      }
      return { result: "deactivated" };
    }
    await delOne(STORE_ACCOUNTS, id);
    return { result: "deleted" };
  }

  async getBills(filter: BillFilter = {}): Promise<BillPage> {
    let items = await getAll<Bill>(STORE_BILLS);
    if (filter.type) items = items.filter((b) => b.type === filter.type);
    if (filter.account_id != null) items = items.filter((b) => b.account_id === filter.account_id);
    if (filter.category) items = items.filter((b) => b.category === filter.category);
    if (filter.keyword) {
      const kw = filter.keyword.toLowerCase();
      items = items.filter(
        (b) => b.note.toLowerCase().includes(kw) || b.category.toLowerCase().includes(kw),
      );
    }
    if (filter.start) items = items.filter((b) => b.date >= filter.start!);
    if (filter.end) items = items.filter((b) => b.date <= filter.end!);
    items.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : b.id - a.id));

    const total = items.length;
    const page = filter.page ?? 1;
    const page_size = filter.page_size ?? 50;
    const startIdx = (page - 1) * page_size;
    const slice = items.slice(startIdx, startIdx + page_size);
    return { items: slice, total, page, page_size };
  }

  async createBill(bill: BillInput): Promise<Bill> {
    const now = new Date().toISOString();
    const b: Omit<Bill, "id"> = {
      uuid: makeUuid(),
      date: bill.date,
      type: bill.type,
      amount: round2(bill.amount),
      category: bill.category,
      note: bill.note ?? "",
      account_id: bill.account_id ?? null,
      reviewed: bill.reviewed ?? false,
      source: bill.source ?? "manual",
      template_id: bill.template_id ?? null,
      created_at: now,
      updated_at: now,
    };
    const key = await putOne(STORE_BILLS, b as unknown as Bill);
    const stored = await getOne<Bill>(STORE_BILLS, key);
    return stored as Bill;
  }

  async updateBill(id: number, bill: BillInput): Promise<Bill> {
    const existing = await getOne<Bill>(STORE_BILLS, id);
    if (!existing) throw new Error("账单不存在");
    const next: Bill = {
      ...existing,
      ...bill,
      amount: round2(bill.amount ?? existing.amount),
      updated_at: new Date().toISOString(),
    };
    await putOne(STORE_BILLS, next);
    return next;
  }

  async deleteBill(id: number): Promise<void> {
    await delOne(STORE_BILLS, id);
  }

  async getStatistics(): Promise<Statistics> {
    const [accounts, bills] = await Promise.all([
      getAll<Account>(STORE_ACCOUNTS),
      getAll<Bill>(STORE_BILLS),
    ]);
    return computeStatistics(accounts, bills);
  }

  async getCategories(): Promise<CategoryInfo[]> {
    return DEFAULT_CATEGORIES;
  }

  async exportData(): Promise<BackupData> {
    const [accounts, bills] = await Promise.all([
      getAll<Account>(STORE_ACCOUNTS),
      getAll<Bill>(STORE_BILLS),
    ]);
    return {
      version: 2,  // 十期：Sync Package v2
      exported_at: new Date().toISOString(),
      device_id: "mobile-local",
      accounts,
      bills,
      transfers: [],
      recurring_rules: [],
      templates: [],
      categories: DEFAULT_CATEGORIES,
    };
  }

  async importData(data: BackupData): Promise<void> {
    // 十期修复：uuid 合并，不再清空全部数据
    for (const a of data.accounts ?? []) {
      await this._mergeOne(STORE_ACCOUNTS, a as unknown as Record<string, unknown>, "id", "uuid");
    }
    for (const b of data.bills ?? []) {
      await this._mergeOne(STORE_BILLS, b as unknown as Record<string, unknown>, "id", "uuid");
    }
  }

  /** 按 uuid 合并单条记录（本地仓库专用，通过 getAll 过滤） */
  private async _mergeOne(store: string, item: Record<string, unknown>, idKey: string, uuidKey: string): Promise<void> {
    const uuid = item[uuidKey] as string | undefined;
    if (!uuid) return;
    const all = await getAll<Record<string, unknown>>(store);
    const existing = all.find((r) => r[uuidKey] === uuid);
    if (existing) {
      const pkgTs = item["updated_at"] as string | undefined;
      const localTs = existing["updated_at"] as string | undefined;
      if (pkgTs && localTs && pkgTs <= localTs) return;
      // 更新：保留本地 id，合并其他字段
      const merged = { ...existing, ...item, [idKey]: existing[idKey], [uuidKey]: uuid };
      await putOne(store, merged);
    } else {
      // 插入新记录：剥离 id 避免冲突
      const now = new Date().toISOString();
      const clean = { ...item };
      delete clean[idKey];
      clean["created_at"] = (clean["created_at"] as string | undefined) ?? now;
      clean["updated_at"] = (clean["updated_at"] as string | undefined) ?? (clean["created_at"] as string | undefined) ?? now;
      await putOne(store, clean);
    }
  }

  async clearAll(): Promise<void> {
    await clearStore(STORE_ACCOUNTS);
    await clearStore(STORE_BILLS);
  }
}

let _local: LocalFinanceRepository | null = null;

export function getLocalRepo(): FinanceRepository {
  if (!_local) _local = new LocalFinanceRepository();
  return _local;
}

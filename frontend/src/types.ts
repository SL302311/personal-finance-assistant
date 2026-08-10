/** 全局类型定义（与后端 schemas 对应） */

export type BillType = "收入" | "支出";
export type CategoryType = "收入" | "支出" | "通用";

/** 分类改为服务端动态配置 */
export interface CategoryInfo {
  id: number;
  name: string;
  type: CategoryType;
  icon: string;
  sort: number;
  active: boolean;
  builtin: boolean;
}

/** 图标兜底（分类接口未加载时使用） */
export const DEFAULT_ICON = "📦";

export interface Bill {
  id: number;
  uuid?: string;           // 九期：同步标识
  date: string; // YYYY-MM-DD
  type: BillType;
  amount: number;
  category: string;
  note: string;
  account_id: number | null; // 三期：归属账户
  reviewed: boolean;          // 四期：是否已对账
  source: string;             // 四期：manual/template/import/recurring
  template_id: number | null; // 四期：来自哪个模板
  created_at?: string;       // 九期
  updated_at?: string;       // 九期
  deleted_at?: string | null; // 九期
}

// 提交给后端的账单载荷：排除响应专属字段（id/reviewed/source/template_id），
// 这些由后端默认值或特定端点处理；此处保留为可选以便特殊场景覆盖。
export type BillInput = Omit<Bill, "id" | "reviewed" | "source" | "template_id"> &
  Partial<Pick<Bill, "reviewed" | "source" | "template_id">>;

// ---------- 四期：常用模板 ----------

export type TemplateType = "收入" | "支出";

export interface BillTemplate {
  id: number;
  name: string;
  type: TemplateType;
  amount: number;
  category: string;
  account_id: number | null;
  note: string;
  sort: number;
  active: boolean;
}

export interface BillTemplateInput {
  name: string;
  type: TemplateType;
  amount: number;
  category: string;
  account_id?: number | null;
  note?: string;
  sort?: number;
}

// ---------- 四期：自动分类规则 ----------

export type RuleTarget = "category" | "account" | "both";
export type RuleMatchMode = "contains" | "equals" | "startswith" | "endswith" | "regex";

export const RULE_MATCH_MODES: { value: RuleMatchMode; label: string }[] = [
  { value: "contains", label: "包含" },
  { value: "equals", label: "完全等于" },
  { value: "startswith", label: "开头是" },
  { value: "endswith", label: "结尾是" },
  { value: "regex", label: "正则" },
];

export interface AutoRule {
  id: number;
  name: string;
  keyword: string;
  match_mode: RuleMatchMode;
  target: RuleTarget;
  category: string | null;
  account_id: number | null;
  priority: number;
  active: boolean;
}

export interface AutoRuleInput {
  name: string;
  keyword: string;
  match_mode?: RuleMatchMode;
  target: RuleTarget;
  category?: string | null;
  account_id?: number | null;
  priority?: number;
}

// ---------- 四期：批量 / 日志 ----------

export interface BatchUpdateInput {
  ids: number[];
  category?: string | null;
  account_id?: number | null;
  date?: string | null;
  note?: string | null;
  reviewed?: boolean | null;
}

export interface BatchDuplicateInput {
  ids: number[];
  reviewed?: boolean;
  target_account_id?: number | null;
  target_date?: string | null;
}

export interface OperationLog {
  id: number;
  action: string;
  target_type: string;
  target_ids: number[];
  created_at: string;
  summary: string;
}

export interface BillPage {
  items: Bill[];
  total: number;
  page: number;
  page_size: number;
}

export interface BillFilter {
  start?: string;
  end?: string;
  type?: BillType;
  category?: string;
  keyword?: string;
  account_id?: number;
  reviewed?: boolean; // 四期：对账状态筛选
  page?: number;
  page_size?: number;
}

// ---------- 账户（三期） ----------

export type AccountType = "现金" | "储蓄卡" | "信用卡" | "支付宝" | "微信" | "其他";

export const ACCOUNT_TYPES: AccountType[] = ["现金", "储蓄卡", "信用卡", "支付宝", "微信", "其他"];

export interface Account {
  id: number;
  uuid?: string;           // 九期：同步标识
  name: string;
  type: AccountType;
  opening_balance: number;
  sort: number;
  active: boolean;
  balance: number; // 实时余额
  statement_day?: number | null; // 七期：信用卡账单日（1-28）
  payment_day?: number | null;   // 七期：信用卡还款日（1-28）
  created_at?: string;       // 九期
  updated_at?: string;       // 九期
  deleted_at?: string | null; // 九期
}

export interface AccountInput {
  name: string;
  type: AccountType;
  opening_balance: number;
  sort?: number;
  statement_day?: number | null; // 七期：信用卡账单日（1-28）
  payment_day?: number | null;   // 七期：信用卡还款日（1-28）
}

// ---------- 转账（三期） ----------

export interface Transfer {
  id: number;
  date: string;
  from_account_id: number;
  to_account_id: number;
  amount: number;
  note: string;
}

export type TransferInput = Omit<Transfer, "id">;

// ---------- 周期账单（三期） ----------

export type Frequency = "每周" | "每月" | "每年" | "自定义";

export const FREQUENCIES: Frequency[] = ["每周", "每月", "每年", "自定义"];

export interface RecurringRule {
  id: number;
  name: string;
  type: BillType;
  amount: number;
  category: string;
  account_id: number;
  frequency: Frequency;
  interval_days: number | null;
  next_date: string;
  active: boolean;
  last_generated: string | null;
}

export interface RecurringInput {
  name: string;
  type: BillType;
  amount: number;
  category: string;
  account_id: number;
  frequency: Frequency;
  interval_days?: number | null;
  next_date: string;
}

export interface RunDueResult {
  generated: number;
  details: string[];
}

// ---------- 七期：信用卡还款视图状态（八期增强） ----------

export type CreditCardStatusStatus =
  | "unconfigured"
  | "not_due"
  | "due_today"
  | "overdue"
  | "paid";

// ---------- 统计 ----------

export interface MonthlyTrend {
  month: string; // YYYY-MM
  expense: number;
  income: number;
}

export interface CategoryStat {
  category: string;
  amount: number;
}

export interface Statistics {
  today_expense: number;
  month_expense: number;
  month_income: number;
  total_income: number;
  total_expense: number;
  balance: number;
  total_assets: number; // 三期：各账户余额合计（净资产）
  credit_debt: number; // 三期：信用卡负债（正数=欠款）
  accounts: Account[]; // 三期：账户分布
  credit_cards: CreditCardStatus[]; // 七期：信用卡还款视图
  monthly_trend: MonthlyTrend[];
  category_stats: CategoryStat[];
}

export interface CreditCardStatus {
  id: number;
  name: string;
  debt: number; // 当前总欠款（正数）
  statement_day: number | null; // 账单日（1-28）
  payment_day: number | null;   // 还款日（1-28）
  due_amount: number;   // 本月应还（账单周期消费）
  paid_amount: number;  // 已还（本周期还款入账）
  remaining: number;    // 待还 = 本月应还 - 已还（>=0）
  status: CreditCardStatusStatus; // 八期：unconfigured/not_due/due_today/overdue/paid
  due_date: string | null;        // 八期：真实还款日（ISO yyyy-mm-dd），None=未配置
  overdue_days: number | null;    // 八期：已逾期天数（>0），None=未逾期
  days_to_payment: number | null; // 距还款日天数（未逾期时有效，逾期/已还时为 None）
}

// ---------- 预算 ----------

export interface BudgetItem {
  category: string;
  icon: string;
  budget: number;
  spent: number;
  ratio: number | null;
}

export interface BudgetOverview {
  month: string;
  total_budget: number | null;
  total_spent: number;
  total_ratio: number | null;
  items: BudgetItem[];
}

// ---------- 月度报表 ----------

export interface DailyExpense {
  day: string; // YYYY-MM-DD
  expense: number;
}

export interface MonthlyReport {
  month: string;
  income: number;
  expense: number;
  balance: number;
  prev_expense: number;
  mom_pct: number | null;
  daily_avg: number;
  top_category: CategoryStat | null;
  large_expenses: Bill[];
  daily_trend: DailyExpense[];
  category_stats: CategoryStat[];
}

// ---------- CSV ----------

export interface ImportResult {
  imported: number;
  skipped: number;
  errors: string[];
}

// ---------- 六期：备份 / 恢复 / 关于 / 更新 ----------

export interface BackupItem {
  name: string;
  size: number; // 字节
  mtime: string; // ISO 时间
}

export interface BackupResult {
  ok: boolean;
  name: string;
  size: number;
  path: string;
}

export interface AboutInfo {
  version: string;
  db_path: string;
  data_dir: string;
  backup_dir: string;
  desktop: boolean;
}

export interface UpdateCheckResult {
  enabled: boolean;
  available?: boolean;
  current?: string;
  latest?: string;
  url?: string;
  notes?: string;
  error?: string;
}

// ---------- 九期：净资产快照 ----------

export interface NetWorthSnapshot {
  id: number;
  date: string;
  total_assets: number;
  credit_debt: number;
  net_worth: number;
  month_income: number;
  month_expense: number;
}

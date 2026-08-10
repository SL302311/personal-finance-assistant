import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  Bot,
  History,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  PenLine,
  Plus,
  ReceiptText,
  Repeat,
  Settings as SettingsIcon,
  Target,
  TrendingUp,
  TriangleAlert,
  Wallet,
  WandSparkles,
} from "lucide-react";
import { ToastProvider, useToast } from "../components/Toast";
import { api } from "../api";
import type { AboutInfo, Account, Bill, BillTemplate, CategoryInfo, Statistics } from "../types";

// 四期性能优化：页面级懒加载，首屏只加载首页，其余按需加载
const Dashboard = lazy(() => import("./Dashboard"));
const Bills = lazy(() => import("./Bills"));
const BillForm = lazy(() => import("./BillForm"));
const Budget = lazy(() => import("./Budget"));
const Reports = lazy(() => import("./Reports"));
const Settings = lazy(() => import("./Settings"));
const Accounts = lazy(() => import("./Accounts"));
const Recurring = lazy(() => import("./Recurring"));
const Automation = lazy(() => import("./Automation"));
const OperationLog = lazy(() => import("./OperationLog"));
const ImportCenter = lazy(() => import("./ImportCenter"));
const NetWorthTrend = lazy(() => import("./NetWorthTrend"));

type Page =
  | "home"
  | "bills"
  | "add"
  | "accounts"
  | "recurring"
  | "automation"
  | "logs"
  | "budget"
  | "reports"
  | "networth"
  | "import"
  | "settings";

interface NavItem {
  key: Page;
  label: string;
  icon: typeof LayoutDashboard;
}

/** 六期：侧边栏按职责分组 */
const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "概览",
    items: [
      { key: "home", label: "首页", icon: LayoutDashboard },
      { key: "reports", label: "报表", icon: BarChart3 },
      { key: "networth", label: "净资产趋势", icon: TrendingUp },
    ],
  },
  {
    title: "记账",
    items: [
      { key: "bills", label: "账单", icon: ReceiptText },
      { key: "add", label: "记一笔", icon: PenLine },
      { key: "recurring", label: "周期账单", icon: Repeat },
      { key: "budget", label: "预算", icon: Target },
    ],
  },
  {
    title: "管理",
    items: [
      { key: "accounts", label: "账户", icon: Wallet },
      { key: "import", label: "导入中心", icon: WandSparkles },
      { key: "automation", label: "自动化", icon: Bot },
      { key: "logs", label: "操作日志", icon: History },
      { key: "settings", label: "设置", icon: SettingsIcon },
    ],
  },
];

const PAGE_TITLES: Record<Page, string> = {
  home: "首页",
  bills: "账单",
  add: "记一笔",
  accounts: "账户",
  recurring: "周期账单",
  automation: "自动化",
  logs: "操作日志",
  budget: "预算",
  reports: "报表",
  networth: "净资产趋势",
  import: "导入中心",
  settings: "设置",
};

/** 品牌 Logo：深青绿圆角方块 + 账本线条 + 铜金书签（与 app_icon.ico 同款） */
function BrandLogo({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect x="2" y="2" width="28" height="28" rx="7" fill="#245B54" />
      <rect x="21" y="2" width="4" height="17" fill="#A66F2B" />
      <line x1="9" y1="12" x2="19" y2="12" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
      <line x1="9" y1="17" x2="17" y2="17" stroke="#fff" strokeWidth="2" strokeLinecap="round" opacity="0.85" />
      <line x1="9" y1="22" x2="14" y2="22" stroke="#fff" strokeWidth="2" strokeLinecap="round" opacity="0.7" />
    </svg>
  );
}

/** 六期：桌面模式启动时静默检查更新，有新版本则提示（不自动下载替换） */
function StartupWatcher() {
  const toast = useToast();
  useEffect(() => {
    api
      .getAbout()
      .then((a) => {
        if (!a.desktop) return;
        api
          .checkUpdate()
          .then((r) => {
            if (r.enabled && r.available && r.latest) {
              toast(`发现新版本 v${r.latest}（当前 v${r.current}），请到设置页查看`, "info");
            }
          })
          .catch(() => {
            /* 静默 */
          });
      })
      .catch(() => {
        /* 静默 */
      });
  }, [toast]);
  return null;
}

/**
 * 桌面壳（八期修复 P1：从 App.tsx 拆出）
 * 自身 hooks 数量固定，避免因窗口缩放跨 768px 触发 React hooks 顺序错误。
 * 由 RootApp（src/App.tsx）按 mode 决定渲染本壳或 MobileShell。
 */
export default function DesktopShell() {
  const [page, setPage] = useState<Page>("home");
  const [collapsed, setCollapsed] = useState(false);
  const [stats, setStats] = useState<Statistics | null>(null);
  const [recentBills, setRecentBills] = useState<Bill[]>([]);
  const [categories, setCategories] = useState<CategoryInfo[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [templates, setTemplates] = useState<BillTemplate[]>([]); // 四期：供记一笔快捷模板使用
  const [about, setAbout] = useState<AboutInfo | null>(null); // 六期：状态栏信息
  const [editing, setEditing] = useState<Bill | null>(null);
  const [error, setError] = useState("");
  const [dataVersion, setDataVersion] = useState(0); // 数据变更信号，各页面据此重新拉取

  /** 全局数据：统计 + 最近账单 + 分类 + 账户 + 模板 */
  const refresh = useCallback(async () => {
    try {
      const [s, p, cats, accs, tpls] = await Promise.all([
        api.getStatistics(),
        api.getBills({ page: 1, page_size: 8 }),
        api.getCategories(),
        api.getAccounts(),
        api.getTemplates(),
      ]);
      setStats(s);
      setRecentBills(p.items);
      setCategories(cats);
      setAccounts(accs);
      setTemplates(tpls);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "网络错误，请确认后端已启动");
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh, dataVersion]);

  /** 启动时生成到期的周期账单（幂等，重复调用不重复入账） */
  useEffect(() => {
    api
      .runDueRecurring()
      .then((r) => {
        if (r.generated > 0) setDataVersion((v) => v + 1);
      })
      .catch(() => {
        /* 后端未启动时静默 */
      });
    api
      .getAbout()
      .then(setAbout)
      .catch(() => {
        /* 静默 */
      });
  }, []);

  /** 各页面完成增删改后调用 */
  const onDataChanged = useCallback(() => setDataVersion((v) => v + 1), []);

  const goEdit = (bill: Bill) => {
    setEditing(bill);
    setPage("add");
  };

  const goAdd = () => {
    setEditing(null);
    setPage("add");
  };

  const handleSaved = () => {
    onDataChanged();
    setEditing(null);
    setPage("bills");
  };

  const navTo = (key: Page) => (key === "add" ? goAdd() : setPage(key));

  return (
    <ToastProvider>
      <StartupWatcher />
      <div className="h-screen flex flex-col bg-canvas text-ink overflow-hidden">
        {/* ===== 标题栏（48px） ===== */}
        <header className="h-12 shrink-0 bg-panel border-b border-line flex items-center px-3 gap-3">
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="w-8 h-8 flex items-center justify-center rounded-lg text-ink-soft hover:bg-hover transition-colors"
            title={collapsed ? "展开侧边栏" : "折叠侧边栏"}
          >
            {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>
          <div className="flex items-center gap-2 select-none">
            <BrandLogo />
            <span className="font-semibold text-[15px] tracking-wide">个人记账助手</span>
          </div>
          <span className="text-ink-faint text-sm hidden sm:inline">/ {PAGE_TITLES[page]}</span>
          <div className="flex-1" />
          <button
            onClick={goAdd}
            className="flex items-center gap-1.5 bg-brand hover:bg-brand-strong text-white rounded-lg px-3.5 h-8 text-sm font-medium transition-colors"
          >
            <Plus size={16} /> 记一笔
          </button>
        </header>

        {/* ===== 主体：侧边栏 + 内容 ===== */}
        <div className="flex-1 flex min-h-0">
          <aside
            className={`shrink-0 bg-panel border-r border-line flex flex-col py-3 transition-all duration-200 ${
              collapsed ? "w-14" : "w-[220px]"
            }`}
          >
            <nav className="flex-1 overflow-y-auto px-2 space-y-4">
              {NAV_GROUPS.map((g) => (
                <div key={g.title}>
                  {!collapsed && (
                    <p className="px-3 mb-1 text-[11px] font-medium text-ink-faint tracking-widest">
                      {g.title}
                    </p>
                  )}
                  <ul className="space-y-0.5">
                    {g.items.map((n) => {
                      const active = page === n.key;
                      const Icon = n.icon;
                      return (
                        <li key={n.key}>
                          <button
                            onClick={() => navTo(n.key)}
                            title={collapsed ? n.label : undefined}
                            className={`w-full flex items-center gap-2.5 rounded-lg h-9 text-sm transition-colors ${
                              collapsed ? "justify-center px-0" : "px-3"
                            } ${
                              active
                                ? "bg-brand-soft text-brand font-medium"
                                : "text-ink-soft hover:bg-hover hover:text-ink"
                            }`}
                          >
                            <Icon size={17} strokeWidth={active ? 2.2 : 1.8} />
                            {!collapsed && <span>{n.label}</span>}
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </nav>
          </aside>

          {/* ===== 内容区 ===== */}
          <main className="flex-1 min-w-0 overflow-y-auto">
            <div className="max-w-[1080px] mx-auto px-6 py-5">
              {error && (
                <div className="mb-4 rounded-lg bg-expense-soft border border-expense/25 text-expense px-4 py-3 text-sm flex items-center gap-2">
                  <TriangleAlert size={16} className="shrink-0" /> {error}
                </div>
              )}

              <Suspense
                fallback={<div className="text-center text-ink-faint py-20">加载中…</div>}
              >
                {page === "home" && (
                  <Dashboard
                    stats={stats}
                    bills={recentBills}
                    categories={categories}
                    accounts={accounts}
                    onAdd={goAdd}
                    onGoBudget={() => setPage("budget")}
                    onGoAccounts={() => setPage("accounts")}
                  />
                )}
                {page === "bills" && (
                  <Bills
                    categories={categories}
                    accounts={accounts}
                    dataVersion={dataVersion}
                    onEdit={goEdit}
                    onChanged={onDataChanged}
                  />
                )}
                {page === "add" && (
                  <BillForm
                    key={editing ? `edit-${editing.id}` : "new"} // 修复一期编辑/新增切换状态残留
                    editing={editing}
                    categories={categories}
                    accounts={accounts}
                    templates={templates}
                    onSaved={handleSaved}
                    onCancel={() => {
                      setEditing(null);
                      setPage(editing ? "bills" : "home");
                    }}
                  />
                )}
                {page === "accounts" && (
                  <Accounts stats={stats} dataVersion={dataVersion} onChanged={onDataChanged} />
                )}
                {page === "recurring" && (
                  <Recurring
                    categories={categories}
                    accounts={accounts}
                    dataVersion={dataVersion}
                    onChanged={onDataChanged}
                  />
                )}
                {page === "automation" && (
                  <Automation
                    categories={categories}
                    accounts={accounts}
                    dataVersion={dataVersion}
                    onChanged={onDataChanged}
                  />
                )}
                {page === "logs" && (
                  <OperationLog dataVersion={dataVersion} onChanged={onDataChanged} />
                )}
                {page === "budget" && (
                  <Budget categories={categories} dataVersion={dataVersion} />
                )}
                {page === "reports" && (
                  <Reports categories={categories} dataVersion={dataVersion} />
                )}
                {page === "networth" && <NetWorthTrend />}
                {page === "import" && <ImportCenter />}
                {page === "settings" && (
                  <Settings dataVersion={dataVersion} onChanged={onDataChanged} />
                )}
              </Suspense>
            </div>
          </main>
        </div>

        {/* ===== 状态栏 ===== */}
        <footer className="h-7 shrink-0 bg-panel border-t border-line flex items-center px-4 gap-4 text-[11px] text-ink-faint select-none">
          <span>v{about?.version ?? "6.0.0"}</span>
          {about?.desktop && <span className="text-brand">桌面模式</span>}
          <span className="flex-1" />
          {stats && (
            <>
              <span>
                本月支出 <b className="text-expense font-medium tabular-nums">¥{stats.month_expense.toFixed(2)}</b>
              </span>
              <span>
                本月收入 <b className="text-income font-medium tabular-nums">¥{stats.month_income.toFixed(2)}</b>
              </span>
              <span>
                净资产 <b className="text-ink-soft font-medium tabular-nums">¥{stats.total_assets.toFixed(2)}</b>
              </span>
            </>
          )}
        </footer>
      </div>
    </ToastProvider>
  );
}

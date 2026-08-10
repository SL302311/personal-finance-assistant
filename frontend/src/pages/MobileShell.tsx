/**
 * 移动壳（八期 T4）
 * 底部 Tab：首页 / 账单 / 记一笔 / 账户 / 设置。
 * 数据统一走 getRepository()（移动模式为 IndexedDB 本地仓库）。
 */
import { useCallback, useEffect, useState } from "react";
import {
  Home,
  ReceiptText,
  Plus,
  Wallet,
  Settings as SettingsIcon,
} from "lucide-react";
import { ToastProvider, useToast } from "../components/Toast";
import { getRepository } from "../repositories/financeRepository";
import type { Account, Bill, CategoryInfo, Statistics } from "../types";
import MobileDashboard from "./mobile/MobileDashboard";
import MobileBills from "./mobile/MobileBills";
import MobileQuickAdd from "./mobile/MobileQuickAdd";
import MobileAccounts from "./mobile/MobileAccounts";
import MobileSettings from "./mobile/MobileSettings";

type Tab = "home" | "bills" | "add" | "accounts" | "settings";

const TABS: { key: Tab; label: string; icon: typeof Home }[] = [
  { key: "home", label: "首页", icon: Home },
  { key: "bills", label: "账单", icon: ReceiptText },
  { key: "add", label: "记一笔", icon: Plus },
  { key: "accounts", label: "账户", icon: Wallet },
  { key: "settings", label: "设置", icon: SettingsIcon },
];

function MobileShellInner() {
  const toast = useToast();
  const repo = getRepository();
  const [tab, setTab] = useState<Tab>("home");
  const [dataVersion, setDataVersion] = useState(0);
  const [stats, setStats] = useState<Statistics | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [categories, setCategories] = useState<CategoryInfo[]>([]);
  const [recent, setRecent] = useState<Bill[]>([]);

  const refresh = useCallback(async () => {
    try {
      const [s, accs, cats, bills] = await Promise.all([
        repo.getStatistics(),
        repo.getAccounts(),
        repo.getCategories(),
        repo.getBills({ page: 1, page_size: 15 }),
      ]);
      setStats(s);
      setAccounts(accs);
      setCategories(cats);
      setRecent(bills.items);
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [repo, toast]);

  useEffect(() => {
    refresh();
  }, [refresh, dataVersion]);

  const onChanged = useCallback(() => setDataVersion((v) => v + 1), []);

  return (
    <div className="h-screen flex flex-col bg-canvas text-ink max-w-md mx-auto relative">
      <main className="flex-1 overflow-y-auto px-4 py-4 pb-24">
        {tab === "home" && (
          <MobileDashboard
            stats={stats}
            recent={recent}
            accounts={accounts}
            onGo={setTab}
            onAdd={() => setTab("add")}
          />
        )}
        {tab === "bills" && <MobileBills repo={repo} onChanged={onChanged} />}
        {tab === "add" && (
          <MobileQuickAdd
            accounts={accounts}
            categories={categories}
            onSaved={onChanged}
            onGoBills={() => setTab("bills")}
          />
        )}
        {tab === "accounts" && (
          <MobileAccounts accounts={accounts} repo={repo} onChanged={onChanged} />
        )}
        {tab === "settings" && <MobileSettings repo={repo} onChanged={onChanged} />}
      </main>

      {/* 底部 Tab 栏 */}
      <nav className="absolute bottom-0 inset-x-0 max-w-md mx-auto bg-panel border-t border-line grid grid-cols-5">
        {TABS.map((t) => {
          const Icon = t.icon;
          const active = tab === t.key;
          return (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`flex flex-col items-center justify-center py-2.5 gap-0.5 transition-colors ${
                active ? "text-brand" : "text-ink-faint"
              }`}
            >
              <Icon size={20} strokeWidth={active ? 2.2 : 1.8} />
              <span className="text-[11px]">{t.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}

export default function MobileShell() {
  return (
    <ToastProvider>
      <MobileShellInner />
    </ToastProvider>
  );
}

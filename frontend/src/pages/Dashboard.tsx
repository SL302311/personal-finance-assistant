/** 首页 Dashboard（六期重做：品牌深青绿 + 数据卡片 + 图表） */
import {
  ArrowRight,
  CalendarDays,
  ChartPie,
  Clock3,
  CreditCard,
  Landmark,
  PenLine,
  Sun,
  Target,
  TrendingUp,
  Vault,
  Wallet,
} from "lucide-react";
import type { Account, Bill, Statistics, CategoryInfo } from "../types";
import { DEFAULT_ICON } from "../types";
import { CreditStatusBadge } from "../components/CreditStatusBadge";
import { fmt } from "../utils";
import { TrendChart, CategoryPie } from "../components/Charts";
import { AccountIcon } from "../components/AccountIcon";

interface Props {
  stats: Statistics | null;
  bills: Bill[];
  categories: CategoryInfo[];
  accounts: Account[];
  onAdd: () => void;
  onGoBudget: () => void;
  onGoAccounts: () => void;
}

export default function Dashboard({ stats, bills, categories, accounts, onAdd, onGoBudget, onGoAccounts }: Props) {
  const recent = bills.slice(0, 8);
  const iconOf = (name: string) =>
    categories.find((c) => c.name === name)?.icon || DEFAULT_ICON;
  const accOf = (id: number | null) =>
    id == null ? null : accounts.find((a) => a.id === id) ?? null;

  return (
    <div className="space-y-5">
      {/* 顶部余额横幅：品牌深青绿 */}
      <section className="rounded-lg bg-brand text-white p-6 relative overflow-hidden">
        {/* 铜金书签装饰（左侧细条，避免遮挡右上按钮） */}
        <div className="absolute left-0 top-0 w-1.5 h-full bg-gold" aria-hidden="true" />
        <div className="flex items-start justify-between">
          <div>
            <p className="text-white/70 text-sm">当前余额（总收入 − 总支出）</p>
            <p className="text-4xl font-bold mt-1 tracking-tight tabular-nums">
              ¥ {stats ? fmt(stats.balance) : "--"}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={onGoBudget}
              className="flex items-center gap-1.5 bg-white/15 hover:bg-white/25 transition-colors rounded-lg px-3.5 py-2 text-sm font-medium"
            >
              <Target size={15} /> 预算
            </button>
            <button
              onClick={onAdd}
              className="flex items-center gap-1.5 bg-white text-brand hover:bg-white/90 transition-colors rounded-lg px-3.5 py-2 text-sm font-semibold"
            >
              <PenLine size={15} /> 记一笔
            </button>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4 mt-6 text-sm">
          <div className="bg-white/10 rounded-lg px-4 py-3">
            <p className="text-white/70">收入总额</p>
            <p className="text-lg font-semibold mt-0.5 tabular-nums">
              ¥ {stats ? fmt(stats.total_income) : "--"}
            </p>
          </div>
          <div className="bg-white/10 rounded-lg px-4 py-3">
            <p className="text-white/70">支出总额</p>
            <p className="text-lg font-semibold mt-0.5 tabular-nums">
              ¥ {stats ? fmt(stats.total_expense) : "--"}
            </p>
          </div>
        </div>
      </section>

      {/* 资产概览 */}
      <section className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          title="净资产"
          value={stats ? `¥ ${fmt(stats.total_assets)}` : "--"}
          icon={<Vault size={16} />}
          accent="text-brand"
        />
        <StatCard
          title="信用卡待还"
          value={stats ? `¥ ${fmt(stats.credit_debt)}` : "--"}
          icon={<CreditCard size={16} />}
          accent="text-expense"
        />
        <StatCard
          title="账户数"
          value={stats ? `${stats.accounts.length}` : "--"}
          icon={<Landmark size={16} />}
          accent="text-ink"
        />
      </section>

      {/* 七期：信用卡还款进度 */}
      {stats && stats.credit_cards.length > 0 && (
        <section className="bg-panel rounded-lg border border-line p-5">
          <h2 className="font-semibold text-ink mb-3 flex items-center gap-1.5">
            <CreditCard size={16} className="text-brand" /> 信用卡还款
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {stats.credit_cards.map((c) => {
              const ratio = c.due_amount > 0 ? Math.min(100, (c.paid_amount / c.due_amount) * 100) : 0;
              const overdue = c.status === "overdue";
              return (
                <div
                  key={c.id}
                  className={`rounded-lg border p-3 ${
                    overdue ? "border-expense/50 bg-expense/5" : "border-line"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <p className="font-medium text-ink text-sm flex items-center gap-1.5">
                      <AccountIcon type="信用卡" size={14} className="text-brand" /> {c.name}
                    </p>
                    <CreditStatusBadge c={c} />
                  </div>
                  <div className="grid grid-cols-3 gap-2 mt-2 text-center">
                    <div>
                      <p className="text-[11px] text-ink-faint">本月应还</p>
                      <p className="text-sm font-semibold text-ink tabular-nums">¥{fmt(c.due_amount)}</p>
                    </div>
                    <div>
                      <p className="text-[11px] text-ink-faint">已还</p>
                      <p className="text-sm font-semibold text-income tabular-nums">¥{fmt(c.paid_amount)}</p>
                    </div>
                    <div>
                      <p className="text-[11px] text-ink-faint">待还</p>
                      <p className="text-sm font-semibold text-expense tabular-nums">¥{fmt(c.remaining)}</p>
                    </div>
                  </div>
                  <div className="mt-2 h-1.5 rounded-full bg-canvas overflow-hidden">
                    <div className="h-full bg-brand" style={{ width: `${ratio}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* 账户余额明细 */}
      {accounts.length > 0 && (
        <section className="bg-panel rounded-lg border border-line p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-ink flex items-center gap-1.5">
              <Wallet size={16} className="text-brand" /> 账户余额
            </h2>
            <button
              onClick={onGoAccounts}
              className="flex items-center gap-0.5 text-xs text-brand hover:underline"
            >
              管理账户 <ArrowRight size={12} />
            </button>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {accounts.map((a) => (
              <div key={a.id} className="rounded-lg border border-line p-3 hover:border-brand/40 transition-colors">
                <p className="text-sm text-ink-soft truncate flex items-center gap-1.5">
                  <AccountIcon type={a.type} size={14} className="text-brand shrink-0" /> {a.name}
                </p>
                <p
                  className={`text-lg font-bold mt-1 tabular-nums ${
                    a.balance < 0 ? "text-expense" : "text-ink"
                  }`}
                >
                  ¥ {fmt(a.balance)}
                </p>
                {a.type === "信用卡" && a.balance < 0 && (
                  <p className="text-xs text-expense/70 mt-0.5">待还 ¥{fmt(-a.balance)}</p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 收入支出统计卡片 */}
      <section className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          title="今日消费"
          value={stats ? `¥ ${fmt(stats.today_expense)}` : "--"}
          icon={<Sun size={16} />}
          accent="text-expense"
        />
        <StatCard
          title="本月消费"
          value={stats ? `¥ ${fmt(stats.month_expense)}` : "--"}
          icon={<CalendarDays size={16} />}
          accent="text-expense"
        />
        <StatCard
          title="本月收入"
          value={stats ? `¥ ${fmt(stats.month_income)}` : "--"}
          icon={<TrendingUp size={16} />}
          accent="text-income"
        />
      </section>

      {/* 图表区 */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-panel rounded-lg border border-line p-5">
          <h2 className="font-semibold text-ink mb-2 flex items-center gap-1.5">
            <TrendingUp size={16} className="text-brand" /> 月度收支趋势
          </h2>
          <TrendChart data={stats?.monthly_trend ?? []} />
        </div>
        <div className="bg-panel rounded-lg border border-line p-5">
          <h2 className="font-semibold text-ink mb-2 flex items-center gap-1.5">
            <ChartPie size={16} className="text-brand" /> 本月支出分类占比
          </h2>
          <CategoryPie data={stats?.category_stats ?? []} />
        </div>
      </section>

      {/* 最近账单 */}
      <section className="bg-panel rounded-lg border border-line p-5">
        <h2 className="font-semibold text-ink mb-3 flex items-center gap-1.5">
          <Clock3 size={16} className="text-brand" /> 最近账单
        </h2>
        {recent.length === 0 ? (
          <p className="text-ink-faint text-sm py-6 text-center">
            还没有账单，点击「记一笔」开始记账吧
          </p>
        ) : (
          <ul className="divide-y divide-line/70">
            {recent.map((b) => {
              const acc = accOf(b.account_id);
              return (
                <li key={b.id} className="flex items-center py-2.5 gap-3">
                  <span className="text-xl w-9 h-9 flex items-center justify-center bg-brand-faint rounded-lg">
                    {iconOf(b.category)}
                  </span>
                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-ink text-sm">
                      {b.category}
                      {b.note && (
                        <span className="text-ink-faint text-xs ml-2 truncate">{b.note}</span>
                      )}
                    </p>
                    <p className="text-xs text-ink-faint flex items-center gap-1 mt-0.5">
                      {b.date} ·{" "}
                      {acc ? (
                        <span className="inline-flex items-center gap-1">
                          <AccountIcon type={acc.type} size={11} /> {acc.name}
                        </span>
                      ) : (
                        "默认账户"
                      )}
                    </p>
                  </div>
                  <span
                    className={`font-semibold tabular-nums text-sm ${
                      b.type === "收入" ? "text-income" : "text-expense"
                    }`}
                  >
                    {b.type === "收入" ? "+" : "-"}¥ {fmt(b.amount)}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

function StatCard({
  title,
  value,
  icon,
  accent,
}: {
  title: string;
  value: string;
  icon: React.ReactNode;
  accent: string;
}) {
  return (
    <div className="bg-panel rounded-lg border border-line p-5">
      <p className="text-sm text-ink-soft flex items-center gap-1.5">
        <span className="text-brand">{icon}</span> {title}
      </p>
      <p className={`text-2xl font-bold mt-1 tabular-nums ${accent}`}>{value}</p>
    </div>
  );
}

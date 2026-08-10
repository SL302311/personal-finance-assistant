/** 移动端首页（八期 T4） */
import { CreditCard, PenLine, ReceiptText, TrendingUp, Wallet } from "lucide-react";
import type { Account, Bill, Statistics } from "../../types";
import { fmt } from "../../utils";
import { AccountIcon } from "../../components/AccountIcon";
import { CreditStatusBadge } from "../../components/CreditStatusBadge";

interface Props {
  stats: Statistics | null;
  recent: Bill[];
  accounts: Account[];
  onGo: (tab: "bills" | "accounts") => void;
  onAdd: () => void;
}

export default function MobileDashboard({ stats, recent, accounts, onGo, onAdd }: Props) {
  return (
    <div className="space-y-4">
      {/* 余额横幅 */}
      <section className="rounded-xl bg-brand text-white p-5 relative overflow-hidden">
        <p className="text-white/70 text-sm">净资产（各账户余额合计）</p>
        <p className="text-3xl font-bold mt-1 tabular-nums">
          ¥ {stats ? fmt(stats.total_assets) : "--"}
        </p>
        <div className="grid grid-cols-2 gap-3 mt-4 text-sm">
          <div className="bg-white/10 rounded-lg px-3 py-2">
            <p className="text-white/70 flex items-center gap-1">
              <TrendingUp size={13} /> 本月收入
            </p>
            <p className="font-semibold tabular-nums">¥ {stats ? fmt(stats.month_income) : "--"}</p>
          </div>
          <div className="bg-white/10 rounded-lg px-3 py-2">
            <p className="text-white/70 flex items-center gap-1">
              <ReceiptText size={13} /> 本月支出
            </p>
            <p className="font-semibold tabular-nums">¥ {stats ? fmt(stats.month_expense) : "--"}</p>
          </div>
        </div>
        <button
          onClick={onAdd}
          className="absolute right-4 top-4 bg-white text-brand rounded-lg px-3 py-1.5 text-sm font-semibold flex items-center gap-1"
        >
          <PenLine size={14} /> 记一笔
        </button>
      </section>

      {/* 信用卡还款状态 */}
      {stats && stats.credit_cards.length > 0 && (
        <section className="rounded-xl bg-panel border border-line p-4">
          <h2 className="font-semibold text-ink mb-2 flex items-center gap-1.5">
            <CreditCard size={16} className="text-brand" /> 信用卡
          </h2>
          <ul className="divide-y divide-line/70">
            {stats.credit_cards.map((c) => (
              <li key={c.id} className="py-2 flex items-center justify-between">
                <span className="text-sm text-ink flex items-center gap-1.5">
                  <AccountIcon type="信用卡" size={14} className="text-brand" /> {c.name}
                </span>
                <CreditStatusBadge c={c} withRemaining />
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* 账户余额 */}
      <section className="rounded-xl bg-panel border border-line p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="font-semibold text-ink flex items-center gap-1.5">
            <Wallet size={16} className="text-brand" /> 账户
          </h2>
          <button onClick={() => onGo("accounts")} className="text-xs text-brand">
            管理
          </button>
        </div>
        <ul className="space-y-1.5">
          {accounts.map((a) => (
            <li key={a.id} className="flex items-center justify-between text-sm">
              <span className="text-ink-soft flex items-center gap-1.5">
                <AccountIcon type={a.type} size={14} className="text-brand" /> {a.name}
              </span>
              <span className={`font-medium tabular-nums ${a.balance < 0 ? "text-expense" : "text-ink"}`}>
                ¥ {fmt(a.balance)}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {/* 最近账单 */}
      <section className="rounded-xl bg-panel border border-line p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="font-semibold text-ink flex items-center gap-1.5">
            <ReceiptText size={16} className="text-brand" /> 最近账单
          </h2>
          <button onClick={() => onGo("bills")} className="text-xs text-brand">
            全部
          </button>
        </div>
        {recent.length === 0 ? (
          <p className="text-ink-faint text-sm py-4 text-center">还没有账单，点「记一笔」开始</p>
        ) : (
          <ul className="space-y-2">
            {recent.map((b) => {
              const acc = accounts.find((a) => a.id === b.account_id);
              return (
                <li key={b.id} className="flex items-center gap-3">
                  <span className="text-lg">{b.category}</span>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-ink truncate">
                      {b.note || b.category}
                      {acc && <span className="text-ink-faint text-xs ml-2">{acc.name}</span>}
                    </p>
                    <p className="text-xs text-ink-faint">{b.date}</p>
                  </div>
                  <span
                    className={`font-semibold tabular-nums ${
                      b.type === "收入" ? "text-income" : "text-expense"
                    }`}
                  >
                    {b.type === "收入" ? "+" : "-"}¥{fmt(b.amount)}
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

/** 移动端账户管理（八期 T4） */
import { useState } from "react";
import type { FinanceRepository } from "../../repositories/financeRepository";
import type { Account, AccountInput, AccountType } from "../../types";
import { useToast } from "../../components/Toast";
import { ACCOUNT_TYPES } from "../../types";
import { AccountIcon } from "../../components/AccountIcon";
import { fmt } from "../../utils";

interface Props {
  accounts: Account[];
  repo: FinanceRepository;
  onChanged: () => void;
}

export default function MobileAccounts({ accounts, repo, onChanged }: Props) {
  const toast = useToast();
  const [name, setName] = useState("");
  const [type, setType] = useState<AccountType>("储蓄卡");
  const [opening, setOpening] = useState("");
  const [stmtDay, setStmtDay] = useState("");
  const [payDay, setPayDay] = useState("");

  const add = async () => {
    const v = Number(opening || 0);
    if (!name.trim() || Number.isNaN(v)) {
      toast("请输入账户名和有效初始余额", "error");
      return;
    }
    const payload: AccountInput = { name: name.trim(), type, opening_balance: v };
    if (type === "信用卡") {
      if (stmtDay) payload.statement_day = Number(stmtDay);
      if (payDay) payload.payment_day = Number(payDay);
    }
    try {
      await repo.createAccount(payload);
      toast("账户已创建");
      setName("");
      setOpening("");
      setStmtDay("");
      setPayDay("");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "创建失败", "error");
    }
  };

  const inputCls =
    "w-full rounded-lg border border-line px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand/35 bg-canvas";

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-ink">账户</h1>

      <ul className="space-y-2">
        {accounts.map((a) => (
          <li key={a.id} className="bg-panel border border-line rounded-lg px-3 py-2.5">
            <div className="flex items-center justify-between">
              <span className="text-sm text-ink flex items-center gap-1.5">
                <AccountIcon type={a.type} size={15} className="text-brand" /> {a.name}
                <span className="text-ink-faint text-xs">· {a.type}</span>
              </span>
              <span className={`font-semibold tabular-nums ${a.balance < 0 ? "text-expense" : "text-ink"}`}>
                ¥{fmt(a.balance)}
              </span>
            </div>
            {a.type === "信用卡" && (a.statement_day || a.payment_day) && (
              <p className="text-xs text-ink-faint mt-1">
                {a.statement_day && <span>账单日 {a.statement_day} 日</span>}
                {a.statement_day && a.payment_day && " · "}
                {a.payment_day && <span>还款日 {a.payment_day} 日</span>}
              </p>
            )}
          </li>
        ))}
      </ul>

      <section className="bg-panel border border-line rounded-xl p-4 space-y-2">
        <h2 className="font-medium text-ink text-sm">新增账户</h2>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="账户名称"
          className={inputCls}
        />
        <select value={type} onChange={(e) => setType(e.target.value as AccountType)} className={inputCls}>
          {ACCOUNT_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <input
          type="number"
          step="0.01"
          value={opening}
          onChange={(e) => setOpening(e.target.value)}
          placeholder="初始余额（可负）"
          className={inputCls}
        />
        {type === "信用卡" && (
          <div className="grid grid-cols-2 gap-2">
            <input
              type="number"
              min={1}
              max={28}
              value={stmtDay}
              onChange={(e) => setStmtDay(e.target.value)}
              placeholder="账单日(1-28)"
              className={inputCls}
            />
            <input
              type="number"
              min={1}
              max={28}
              value={payDay}
              onChange={(e) => setPayDay(e.target.value)}
              placeholder="还款日(1-28)"
              className={inputCls}
            />
          </div>
        )}
        <button
          onClick={add}
          className="w-full py-2.5 rounded-lg bg-brand text-white font-semibold"
        >
          + 新增账户
        </button>
      </section>
    </div>
  );
}

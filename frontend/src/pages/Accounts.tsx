/** 账户管理：账户卡片 + 余额总览 + 转账 */
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import { ArrowLeftRight, CreditCard, Wallet } from "lucide-react";
import type { Account, AccountInput, AccountType, CreditCardStatus, Statistics, Transfer } from "../types";
import { ACCOUNT_TYPES } from "../types";
import { AccountIcon } from "../components/AccountIcon";
import { CreditStatusBadge } from "../components/CreditStatusBadge";
import { fmt, localToday } from "../utils";

interface Props {
  stats: Statistics | null;
  dataVersion: number;
  onChanged: () => void;
}

const inputCls =
  "rounded-lg border border-line px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand/35";
const btnCls =
  "bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium";

export default function Accounts({ stats, dataVersion, onChanged }: Props) {
  const toast = useToast();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [transfers, setTransfers] = useState<Transfer[]>([]);
  const [editing, setEditing] = useState<Account | null>(null);

  // 新增账户表单
  const [name, setName] = useState("");
  const [type, setType] = useState<AccountType>("储蓄卡");
  const [opening, setOpening] = useState("");
  // 七期：信用卡账单日 / 还款日
  const [stmtDay, setStmtDay] = useState("");
  const [payDay, setPayDay] = useState("");

  // 转账表单
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState("");
  const [trAmount, setTrAmount] = useState("");
  const [trDate, setTrDate] = useState(localToday());
  const [trNote, setTrNote] = useState("");

  const load = useCallback(async () => {
    try {
      const [accs, trs] = await Promise.all([
        api.getAccounts(true),
        api.getTransfers(),
      ]);
      setAccounts(accs);
      setTransfers(trs.slice(0, 10));
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  const activeAccounts = accounts.filter((a) => a.active);
  const totalAssets = activeAccounts.reduce((s, a) => s + a.balance, 0);
  const creditDebt = activeAccounts
    .filter((a) => a.type === "信用卡" && a.balance < 0)
    .reduce((s, a) => s - a.balance, 0);
  const accName = (id: number) => accounts.find((a) => a.id === id)?.name ?? `#${id}`;
  // 八期：信用卡还款状态（来自统计接口，避免前端重复后端计算逻辑）
  const ccMap = new Map<number, CreditCardStatus>(
    (stats?.credit_cards ?? []).map((c) => [c.id, c]),
  );

  const addAccount = async () => {
    const v = Number(opening || 0);
    if (!name.trim() || Number.isNaN(v)) {
      toast("请输入账户名称和有效初始余额", "error");
      return;
    }
    const payload: AccountInput = { name: name.trim(), type, opening_balance: v };
    if (type === "信用卡") {
      if (stmtDay) payload.statement_day = Number(stmtDay);
      if (payDay) payload.payment_day = Number(payDay);
    }
    try {
      await api.createAccount(payload);
      setName("");
      setOpening("");
      setStmtDay("");
      setPayDay("");
      toast("账户已创建");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "创建失败", "error");
    }
  };

  const saveEdit = async () => {
    if (!editing) return;
    try {
      await api.updateAccount(editing.id, {
        name: editing.name,
        type: editing.type,
        opening_balance: editing.opening_balance,
        sort: editing.sort,
        statement_day: editing.statement_day ?? null,
        payment_day: editing.payment_day ?? null,
      });
      setEditing(null);
      toast("账户已更新");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "保存失败", "error");
    }
  };

  const toggleActive = async (acc: Account) => {
    try {
      await api.updateAccount(acc.id, { active: !acc.active });
      toast(acc.active ? "账户已停用" : "账户已启用");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  const removeAccount = async (acc: Account) => {
    if (!window.confirm(`确定删除账户「${acc.name}」？被引用的账户将转为停用。`)) return;
    try {
      const r = await api.deleteAccount(acc.id);
      toast(r.result === "deleted" ? "账户已删除" : "账户已停用（存在历史引用）");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "删除失败", "error");
    }
  };

  const doTransfer = async () => {
    const v = Number(trAmount);
    if (!fromId || !toId || fromId === toId || Number.isNaN(v) || v <= 0) {
      toast("请选择不同的转出/转入账户并输入有效金额", "error");
      return;
    }
    try {
      await api.createTransfer({
        date: trDate,
        from_account_id: Number(fromId),
        to_account_id: Number(toId),
        amount: v,
        note: trNote.trim(),
      });
      setTrAmount("");
      setTrNote("");
      toast("转账成功");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "转账失败", "error");
    }
  };

  const removeTransfer = async (t: Transfer) => {
    if (!window.confirm(`删除这笔转账？两侧账户余额将回滚。`)) return;
    try {
      await api.deleteTransfer(t.id);
      toast("转账已删除");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "删除失败", "error");
    }
  };

  return (
    <div className="space-y-4">
      {/* 资产总览 */}
      <section className="rounded-lg bg-brand text-white p-6 relative overflow-hidden">
        <div className="absolute left-0 top-0 w-1.5 h-full bg-gold" aria-hidden="true" />
        <p className="text-white/70 text-sm">净资产（各账户余额合计，含信用卡负债）</p>
        <p className="text-4xl font-bold mt-1 tracking-tight tabular-nums">¥ {fmt(totalAssets)}</p>
        {creditDebt > 0 && (
          <p className="text-sm mt-2 text-white/80 flex items-center gap-1.5">
            <CreditCard size={14} /> 信用卡待还：¥ {fmt(creditDebt)}
          </p>
        )}
      </section>

      {/* 账户卡片 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <h2 className="font-semibold text-ink mb-4 flex items-center gap-1.5">
          <Wallet size={16} className="text-brand" /> 我的账户
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {accounts.map((a) => {
            const cc = a.type === "信用卡" ? ccMap.get(a.id) : undefined;
            const overdue = !!cc && cc.status === "overdue";
            return (
            <div
              key={a.id}
              className={`rounded-lg border p-4 ${
                !a.active
                  ? "border-line bg-canvas/70 opacity-60"
                  : overdue
                    ? "border-expense/50 bg-expense/5"
                    : "border-line"
              }`}
            >
              {editing?.id === a.id ? (
                <div className="space-y-2">
                  <input
                    value={editing.name}
                    onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                    className={`${inputCls} w-full`}
                  />
                  <div className="flex gap-2">
                    <select
                      value={editing.type}
                      onChange={(e) =>
                        setEditing({ ...editing, type: e.target.value as AccountType })
                      }
                      className={`${inputCls} flex-1`}
                    >
                      {ACCOUNT_TYPES.map((t) => (
                        <option key={t} value={t}>
                          {t}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.01"
                      value={editing.opening_balance}
                      onChange={(e) =>
                        setEditing({ ...editing, opening_balance: Number(e.target.value) })
                      }
                      className={`${inputCls} w-28`}
                      title="初始余额"
                    />
                  </div>
                  <div className="flex gap-2">
                    <button onClick={saveEdit} className={`${btnCls} flex-1`}>
                      保存
                    </button>
                    <button
                      onClick={() => setEditing(null)}
                      className="flex-1 rounded-lg border border-line px-4 py-2 text-sm text-ink-soft hover:bg-hover"
                    >
                      取消
                    </button>
                  </div>
                  {editing.type === "信用卡" && (
                    <div className="flex gap-2">
                      <label className="flex-1 text-xs text-ink-faint">
                        账单日
                        <input
                          type="number"
                          min={1}
                          max={28}
                          value={editing.statement_day ?? ""}
                          onChange={(e) =>
                            setEditing({
                              ...editing,
                              statement_day: e.target.value ? Number(e.target.value) : null,
                            })
                          }
                          className={`${inputCls} w-full mt-1`}
                          placeholder="1-28"
                        />
                      </label>
                      <label className="flex-1 text-xs text-ink-faint">
                        还款日
                        <input
                          type="number"
                          min={1}
                          max={28}
                          value={editing.payment_day ?? ""}
                          onChange={(e) =>
                            setEditing({
                              ...editing,
                              payment_day: e.target.value ? Number(e.target.value) : null,
                            })
                          }
                          className={`${inputCls} w-full mt-1`}
                          placeholder="1-28"
                        />
                      </label>
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-ink inline-flex items-center gap-1.5">
                      <AccountIcon type={a.type} size={15} className="text-brand" /> {a.name}
                      {!a.active && (
                        <span className="ml-1 text-xs text-ink-faint">（停用）</span>
                      )}
                    </span>
                    <span className="text-xs text-ink-faint">{a.type}</span>
                  </div>
                  <p
                    className={`text-2xl font-bold mt-2 ${
                      a.balance < 0 ? "text-expense" : "text-ink"
                    }`}
                  >
                    ¥ {fmt(a.balance)}
                  </p>
                  <p className="text-xs text-ink-faint mt-0.5">
                    初始余额 ¥{fmt(a.opening_balance)}
                  </p>
                  {a.type === "信用卡" && (a.statement_day || a.payment_day) && (
                    <p className="text-xs text-ink-faint mt-1 flex items-center gap-2">
                      {a.statement_day && <span>账单日 {a.statement_day} 日</span>}
                      {a.payment_day && <span>还款日 {a.payment_day} 日</span>}
                    </p>
                  )}
                  {cc && cc.status !== "unconfigured" && (
                    <div className="mt-1">
                      <CreditStatusBadge c={cc} withRemaining />
                    </div>
                  )}
                  <div className="flex gap-3 mt-3 text-xs">
                    <button
                      onClick={() => setEditing({ ...a })}
                      className="text-brand hover:underline"
                    >
                      编辑
                    </button>
                    <button
                      onClick={() => toggleActive(a)}
                      className="text-ink-soft hover:underline"
                    >
                      {a.active ? "停用" : "启用"}
                    </button>
                    <button
                      onClick={() => removeAccount(a)}
                      className="text-expense/80 hover:underline"
                    >
                      删除
                    </button>
                  </div>
                </>
              )}
            </div>
            );
          })}
        </div>

        {/* 新增账户 */}
        <div className="flex flex-wrap items-center gap-2 mt-5 pt-4 border-t border-line">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="账户名称"
            className={`${inputCls} w-36`}
          />
          <select
            value={type}
            onChange={(e) => setType(e.target.value as AccountType)}
            className={inputCls}
          >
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
            className={`${inputCls} w-36`}
          />
          {type === "信用卡" && (
            <>
              <input
                type="number"
                min={1}
                max={28}
                value={stmtDay}
                onChange={(e) => setStmtDay(e.target.value)}
                placeholder="账单日"
                className={`${inputCls} w-24`}
                title="信用卡账单日（1-28）"
              />
              <input
                type="number"
                min={1}
                max={28}
                value={payDay}
                onChange={(e) => setPayDay(e.target.value)}
                placeholder="还款日"
                className={`${inputCls} w-24`}
                title="信用卡还款日（1-28）"
              />
            </>
          )}
          <button onClick={addAccount} className={btnCls}>
            + 新增账户
          </button>
        </div>
      </section>

      {/* 转账 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <h2 className="font-semibold text-ink mb-4 flex items-center gap-1.5">
          <ArrowLeftRight size={16} className="text-brand" /> 账户转账
        </h2>
        <p className="text-xs text-ink-faint mb-3">
          转账只变动两侧账户余额，不计入收入/支出统计。
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <select value={fromId} onChange={(e) => setFromId(e.target.value)} className={inputCls}>
            <option value="">转出账户</option>
            {activeAccounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}（¥{fmt(a.balance)}）
              </option>
            ))}
          </select>
          <span className="text-ink-faint">→</span>
          <select value={toId} onChange={(e) => setToId(e.target.value)} className={inputCls}>
            <option value="">转入账户</option>
            {activeAccounts
              .filter((a) => String(a.id) !== fromId)
              .map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
          </select>
          <input
            type="number"
            min="0.01"
            step="0.01"
            value={trAmount}
            onChange={(e) => setTrAmount(e.target.value)}
            placeholder="金额"
            className={`${inputCls} w-28`}
          />
          <input
            type="date"
            value={trDate}
            onChange={(e) => setTrDate(e.target.value)}
            className={inputCls}
          />
          <input
            value={trNote}
            onChange={(e) => setTrNote(e.target.value)}
            placeholder="备注（可选）"
            className={`${inputCls} w-36`}
          />
          <button onClick={doTransfer} className={btnCls}>
            转账
          </button>
        </div>

        {/* 最近转账 */}
        {transfers.length > 0 ? (
          <ul className="divide-y divide-line/70 mt-4">
            {transfers.map((t) => (
              <li key={t.id} className="flex items-center py-2.5 gap-3 text-sm">
                <span className="text-ink-faint w-24">{t.date}</span>
                <span className="flex-1 text-ink">
                  {accName(t.from_account_id)} → {accName(t.to_account_id)}
                  {t.note && <span className="text-ink-faint ml-2">{t.note}</span>}
                </span>
                <span className="font-semibold text-ink">¥ {fmt(t.amount)}</span>
                <button
                  onClick={() => removeTransfer(t)}
                  className="text-xs text-ink-faint hover:text-expense/80"
                >
                  删除
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-ink-faint text-sm mt-4">暂无转账记录</p>
        )}
      </section>
    </div>
  );
}

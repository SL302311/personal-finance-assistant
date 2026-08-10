/** 周期账单：规则管理 + 到期生成 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, Repeat, Zap } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type { Account, BillType, CategoryInfo, Frequency, RecurringRule } from "../types";
import { DEFAULT_ICON, FREQUENCIES } from "../types";
import { fmt, localToday } from "../utils";

interface Props {
  categories: CategoryInfo[];
  accounts: Account[];
  dataVersion: number;
  onChanged: () => void;
}

const inputCls =
  "rounded-lg border border-line px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand/35";
const btnCls =
  "bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium";

export default function Recurring({ categories, accounts, dataVersion, onChanged }: Props) {
  const toast = useToast();
  const [rules, setRules] = useState<RecurringRule[]>([]);

  // 新增规则表单
  const [name, setName] = useState("");
  const [type, setType] = useState<BillType>("支出");
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState("");
  const [accountId, setAccountId] = useState("");
  const [frequency, setFrequency] = useState<Frequency>("每月");
  const [intervalDays, setIntervalDays] = useState("");
  const [nextDate, setNextDate] = useState(localToday());

  const load = useCallback(async () => {
    try {
      setRules(await api.getRecurringRules());
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  const availableCats = useMemo(
    () => categories.filter((c) => c.active && (c.type === "通用" || c.type === type)),
    [categories, type],
  );
  const iconOf = (n: string) => categories.find((c) => c.name === n)?.icon || DEFAULT_ICON;
  const accName = (id: number) => {
    const a = accounts.find((x) => x.id === id);
    return a ? a.name : `#${id}`;
  };

  const addRule = async () => {
    const v = Number(amount);
    if (!name.trim() || Number.isNaN(v) || v <= 0 || !category || !accountId || !nextDate) {
      toast("请完整填写规则（名称/金额/分类/账户/下次日期）", "error");
      return;
    }
    if (frequency === "自定义" && !Number(intervalDays)) {
      toast("自定义频率需要填写间隔天数", "error");
      return;
    }
    try {
      await api.createRecurringRule({
        name: name.trim(),
        type,
        amount: v,
        category,
        account_id: Number(accountId),
        frequency,
        interval_days: frequency === "自定义" ? Number(intervalDays) : null,
        next_date: nextDate,
      });
      setName("");
      setAmount("");
      toast("周期规则已创建");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "创建失败", "error");
    }
  };

  const runDue = async () => {
    try {
      const r = await api.runDueRecurring();
      if (r.generated === 0) {
        toast("没有到期的周期账单");
      } else {
        toast(`已生成 ${r.generated} 笔账单`);
        onChanged();
      }
    } catch (e) {
      toast(e instanceof Error ? e.message : "生成失败", "error");
    }
  };

  const toggleActive = async (rule: RecurringRule) => {
    try {
      await api.updateRecurringRule(rule.id, { active: !rule.active });
      toast(rule.active ? "规则已暂停" : "规则已启用");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  const removeRule = async (rule: RecurringRule) => {
    if (!window.confirm(`停用周期规则「${rule.name}」？已生成的历史账单不受影响。`)) return;
    try {
      await api.deleteRecurringRule(rule.id);
      toast("规则已停用");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  // 行内编辑
  const [editingId, setEditingId] = useState<number | null>(null);
  const [edit, setEdit] = useState<{
    name: string;
    type: BillType;
    amount: string;
    category: string;
    account_id: string;
    frequency: Frequency;
    interval_days: string;
    next_date: string;
  } | null>(null);

  const startEdit = (r: RecurringRule) => {
    setEditingId(r.id);
    setEdit({
      name: r.name,
      type: r.type,
      amount: String(r.amount),
      category: r.category,
      account_id: String(r.account_id),
      frequency: r.frequency,
      interval_days: r.interval_days != null ? String(r.interval_days) : "",
      next_date: r.next_date,
    });
  };
  const cancelEdit = () => {
    setEditingId(null);
    setEdit(null);
  };
  const saveEdit = async (r: RecurringRule) => {
    if (!edit) return;
    const v = Number(edit.amount);
    if (!edit.name.trim() || Number.isNaN(v) || v <= 0 || !edit.category || !edit.account_id || !edit.next_date) {
      toast("请完整填写规则信息", "error");
      return;
    }
    if (edit.frequency === "自定义" && !Number(edit.interval_days)) {
      toast("自定义频率需要填写间隔天数", "error");
      return;
    }
    try {
      await api.updateRecurringRule(r.id, {
        name: edit.name.trim(),
        type: edit.type,
        amount: v,
        category: edit.category,
        account_id: Number(edit.account_id),
        frequency: edit.frequency,
        interval_days: edit.frequency === "自定义" ? Number(edit.interval_days) : null,
        next_date: edit.next_date,
      });
      toast("规则已更新");
      setEditingId(null);
      setEdit(null);
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "更新失败", "error");
    }
  };

  const today = localToday();

  return (
    <div className="space-y-4">
      <section className="bg-panel rounded-lg border border-line p-6">
        <div className="flex items-center justify-between mb-1">
          <h2 className="font-semibold text-ink flex items-center gap-1.5">
            <Repeat size={16} className="text-brand" /> 周期账单规则
          </h2>
          <button onClick={runDue} className={`${btnCls} flex items-center gap-1.5`}>
            <Zap size={14} /> 生成到期账单
          </button>
        </div>
        <p className="text-xs text-ink-faint mb-4">
          工资、房租、订阅等重复账单到期自动生成（打开应用时也会自动检查，重复运行不会重复入账）。
        </p>

        {rules.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-ink-faint border-b border-line">
                  <th className="py-2 pr-3 font-medium">名称</th>
                  <th className="py-2 pr-3 font-medium">类型</th>
                  <th className="py-2 pr-3 font-medium">金额</th>
                  <th className="py-2 pr-3 font-medium">分类</th>
                  <th className="py-2 pr-3 font-medium">账户</th>
                  <th className="py-2 pr-3 font-medium">频率</th>
                  <th className="py-2 pr-3 font-medium">下次日期</th>
                  <th className="py-2 font-medium">操作</th>
                </tr>
              </thead>
              <tbody>
                {rules.map((r) => {
                  const isEdit = editingId === r.id && edit;
                  const editCats = edit
                    ? categories.filter(
                        (c) => c.active && (c.type === "通用" || c.type === edit.type),
                      )
                    : [];
                  return (
                    <tr
                      key={r.id}
                      className={`border-b border-slate-50 ${r.active ? "" : "opacity-50"}`}
                    >
                      {isEdit ? (
                        <>
                          <td className="py-2 pr-3">
                            <input
                              value={edit.name}
                              onChange={(e) => setEdit({ ...edit, name: e.target.value })}
                              className={`${inputCls} w-28`}
                            />
                          </td>
                          <td className="py-2 pr-3">
                            <select
                              value={edit.type}
                              onChange={(e) => setEdit({ ...edit, type: e.target.value as BillType, category: "" })}
                              className={inputCls}
                            >
                              <option value="支出">支出</option>
                              <option value="收入">收入</option>
                            </select>
                          </td>
                          <td className="py-2 pr-3">
                            <input
                              type="number"
                              min="0.01"
                              step="0.01"
                              value={edit.amount}
                              onChange={(e) => setEdit({ ...edit, amount: e.target.value })}
                              className={`${inputCls} w-24`}
                            />
                          </td>
                          <td className="py-2 pr-3">
                            <select
                              value={edit.category}
                              onChange={(e) => setEdit({ ...edit, category: e.target.value })}
                              className={inputCls}
                            >
                              <option value="">分类</option>
                              {editCats.map((c) => (
                                <option key={c.id} value={c.name}>
                                  {c.icon} {c.name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="py-2 pr-3">
                            <select
                              value={edit.account_id}
                              onChange={(e) => setEdit({ ...edit, account_id: e.target.value })}
                              className={inputCls}
                            >
                              <option value="">账户</option>
                              {accounts.map((a) => (
                                <option key={a.id} value={a.id}>
                                  {a.name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="py-2 pr-3">
                            <select
                              value={edit.frequency}
                              onChange={(e) => setEdit({ ...edit, frequency: e.target.value as Frequency })}
                              className={inputCls}
                            >
                              {FREQUENCIES.map((f) => (
                                <option key={f} value={f}>
                                  {f}
                                </option>
                              ))}
                            </select>
                            {edit.frequency === "自定义" && (
                              <input
                                type="number"
                                min="1"
                                value={edit.interval_days}
                                onChange={(e) => setEdit({ ...edit, interval_days: e.target.value })}
                                placeholder="天"
                                className={`${inputCls} w-16 mt-1`}
                              />
                            )}
                          </td>
                          <td className="py-2 pr-3">
                            <input
                              type="date"
                              value={edit.next_date}
                              onChange={(e) => setEdit({ ...edit, next_date: e.target.value })}
                              className={inputCls}
                            />
                          </td>
                          <td className="py-2 text-xs whitespace-nowrap">
                            <button
                              onClick={() => saveEdit(r)}
                              className="text-income hover:underline mr-3"
                            >
                              保存
                            </button>
                            <button onClick={cancelEdit} className="text-ink-faint hover:underline">
                              取消
                            </button>
                          </td>
                        </>
                      ) : (
                        <>
                          <td className="py-2.5 pr-3 font-medium text-ink">
                            {r.name}
                            {!r.active && <span className="text-xs text-ink-faint">（停用）</span>}
                          </td>
                          <td className="py-2.5 pr-3">
                            <span className={r.type === "收入" ? "text-income" : "text-expense"}>
                              {r.type}
                            </span>
                          </td>
                          <td className="py-2.5 pr-3 font-semibold">¥ {fmt(r.amount)}</td>
                          <td className="py-2.5 pr-3">
                            {iconOf(r.category)} {r.category}
                          </td>
                          <td className="py-2.5 pr-3 text-ink-soft">{accName(r.account_id)}</td>
                          <td className="py-2.5 pr-3">
                            {r.frequency}
                            {r.frequency === "自定义" && r.interval_days ? `（${r.interval_days}天）` : ""}
                          </td>
                          <td className="py-2.5 pr-3">
                            <span
                              className={
                                r.active && r.next_date <= today
                                  ? "text-warn font-semibold"
                                  : "text-ink-soft"
                              }
                            >
                              {r.next_date}
                              {r.active && r.next_date <= today && " ⏰"}
                            </span>
                          </td>
                          <td className="py-2.5 text-xs whitespace-nowrap">
                            <button
                              onClick={() => startEdit(r)}
                              className="text-brand hover:underline mr-3"
                            >
                              编辑
                            </button>
                            <button
                              onClick={() => toggleActive(r)}
                              className="text-brand hover:underline mr-3"
                            >
                              {r.active ? "暂停" : "启用"}
                            </button>
                            <button
                              onClick={() => removeRule(r)}
                              className="text-expense/80 hover:underline"
                            >
                              停用
                            </button>
                          </td>
                        </>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-ink-faint text-sm py-6 text-center">
            还没有周期规则，在下方添加工资、房租、订阅等重复账单吧
          </p>
        )}
      </section>

      {/* 新增规则 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <h2 className="font-semibold text-ink mb-4 flex items-center gap-1.5">
          <Plus size={16} className="text-brand" /> 新增周期规则
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="名称（如：房租）"
            className={`${inputCls} w-36`}
          />
          <select
            value={type}
            onChange={(e) => {
              setType(e.target.value as BillType);
              setCategory("");
            }}
            className={inputCls}
          >
            <option value="支出">支出</option>
            <option value="收入">收入</option>
          </select>
          <input
            type="number"
            min="0.01"
            step="0.01"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="金额"
            className={`${inputCls} w-28`}
          />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className={inputCls}
          >
            <option value="">选择分类</option>
            {availableCats.map((c) => (
              <option key={c.id} value={c.name}>
                {c.icon} {c.name}
              </option>
            ))}
          </select>
          <select
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            className={inputCls}
          >
            <option value="">选择账户</option>
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          <select
            value={frequency}
            onChange={(e) => setFrequency(e.target.value as Frequency)}
            className={inputCls}
          >
            {FREQUENCIES.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
          {frequency === "自定义" && (
            <input
              type="number"
              min="1"
              value={intervalDays}
              onChange={(e) => setIntervalDays(e.target.value)}
              placeholder="间隔天数"
              className={`${inputCls} w-28`}
            />
          )}
          <input
            type="date"
            value={nextDate}
            onChange={(e) => setNextDate(e.target.value)}
            className={inputCls}
            title="下次生成日期"
          />
          <button onClick={addRule} className={btnCls}>
            + 添加规则
          </button>
        </div>
      </section>
    </div>
  );
}

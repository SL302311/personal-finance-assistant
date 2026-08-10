/** 记一笔 / 编辑账单（六期视觉重做：品牌 token + lucide 图标） */
import { useEffect, useMemo, useState } from "react";
import { CircleAlert, Minus, PenLine, Plus, Zap } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type { Account, Bill, BillInput, BillTemplate, BillType, CategoryInfo } from "../types";
import { localToday } from "../utils";

interface Props {
  editing: Bill | null; // null = 新增
  categories: CategoryInfo[];
  accounts: Account[];
  templates: BillTemplate[]; // 四期：快捷模板
  onSaved: () => void;
  onCancel: () => void;
}

export default function BillForm({ editing, categories, accounts, templates, onSaved, onCancel }: Props) {
  const toast = useToast();
  const [type, setType] = useState<BillType>(editing?.type ?? "支出");
  const [amount, setAmount] = useState(editing ? String(editing.amount) : "");
  const [category, setCategory] = useState(editing?.category ?? "");
  const [date, setDate] = useState(editing?.date ?? localToday());
  const [note, setNote] = useState(editing?.note ?? "");
  const [accountId, setAccountId] = useState<number | null>(editing?.account_id ?? null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  /** 四期：点击模板一键预填表单（可再手动调整） */
  const applyTemplate = (tpl: BillTemplate) => {
    setType(tpl.type);
    setAmount(String(tpl.amount));
    setCategory(tpl.category);
    setAccountId(tpl.account_id);
    setNote(tpl.note || "");
  };

  /** 新增账单：账户列表加载后默认选中第一个（仅当用户未手动选择时） */
  useEffect(() => {
    if (accountId == null && !editing && accounts.length > 0) {
      setAccountId(accounts[0].id);
    }
  }, [accounts, accountId, editing]);

  /** 当前类型可用的分类 */
  const available = useMemo(
    () => categories.filter((c) => c.active && (c.type === "通用" || c.type === type)),
    [categories, type]
  );

  /** 四期增强：快捷模板按当前归属账户隔离（通用模板 + 该账户专属模板） */
  const visibleTemplates = useMemo(
    () => templates.filter((t) => t.active && (t.account_id == null || t.account_id === accountId)),
    [templates, accountId],
  );

  /** 切换类型时若当前分类不适用则清空 */
  const switchType = (t: BillType) => {
    setType(t);
    if (!categories.some((c) => c.name === category && (c.type === "通用" || c.type === t))) {
      setCategory("");
    }
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const value = Number(amount);
    if (!amount || Number.isNaN(value) || value <= 0) {
      setError("请输入大于 0 的金额");
      return;
    }
    if (!category) {
      setError("请选择分类");
      return;
    }
    if (!date) {
      setError("请选择日期");
      return;
    }
    const payload: BillInput = { date, type, amount: value, category, note: note.trim(), account_id: accountId };
    setSubmitting(true);
    setError("");
    try {
      if (editing) {
        await api.updateBill(editing.id, payload);
        toast("修改已保存");
      } else {
        await api.createBill(payload);
        toast("记账成功");
      }
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存失败");
    } finally {
      setSubmitting(false);
    }
  };

  const fieldCls =
    "mt-1 w-full rounded-lg border border-line px-4 py-2.5 bg-panel text-ink focus:outline-none focus:ring-2 focus:ring-brand/35 focus:border-brand/50";

  return (
    <div className="max-w-xl mx-auto">
      <form onSubmit={submit} className="bg-panel rounded-lg border border-line p-6 space-y-5">
        <h2 className="font-semibold text-ink text-lg flex items-center gap-2">
          <PenLine size={18} className="text-brand" />
          {editing ? "编辑账单" : "记一笔"}
        </h2>

        {/* 类型切换 */}
        <div className="grid grid-cols-2 gap-2 bg-canvas rounded-lg p-1 border border-line">
          {(["支出", "收入"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => switchType(t)}
              className={`py-2 rounded-lg text-sm font-medium transition-colors ${
                type === t
                  ? t === "支出"
                    ? "bg-expense text-white"
                    : "bg-income text-white"
                  : "text-ink-soft hover:text-ink"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {/* 四期：快捷模板（一键预填，可再修改） */}
        {visibleTemplates.length > 0 && (
          <div>
            <span className="text-sm text-ink-soft flex items-center gap-1">
              <Zap size={13} className="text-gold" /> 快捷模板
            </span>
            <div className="flex flex-wrap gap-2 mt-1.5">
              {visibleTemplates.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => applyTemplate(t)}
                  title={`${t.type} ¥${t.amount} · ${t.category}`}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-sm border border-line text-ink-soft hover:border-brand/50 hover:text-brand hover:bg-brand-faint transition-colors"
                >
                  {t.type === "支出" ? (
                    <Minus size={12} className="text-expense" />
                  ) : (
                    <Plus size={12} className="text-income" />
                  )}
                  {t.name}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* 金额 */}
        <label className="block">
          <span className="text-sm text-ink-soft">金额（¥）</span>
          <input
            type="number"
            step="0.01"
            min="0.01"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="0.00"
            className={`${fieldCls} py-3 text-2xl font-semibold tabular-nums`}
            autoFocus
          />
        </label>

        {/* 分类选择 */}
        <div>
          <span className="text-sm text-ink-soft">分类</span>
          {available.length === 0 ? (
            <p className="text-sm text-ink-faint mt-2">暂无可用分类，请到「设置」新增</p>
          ) : (
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 mt-1.5">
              {available.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setCategory(c.name)}
                  className={`rounded-lg border py-2.5 text-sm flex flex-col items-center gap-0.5 transition-colors ${
                    category === c.name
                      ? "border-brand bg-brand-soft text-brand font-medium"
                      : "border-line text-ink-soft hover:border-brand/40"
                  }`}
                >
                  <span className="text-lg">{c.icon}</span>
                  {c.name}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* 日期 */}
        <label className="block">
          <span className="text-sm text-ink-soft">日期</span>
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className={fieldCls} />
        </label>

        {/* 归属账户 */}
        <label className="block">
          <span className="text-sm text-ink-soft">归属账户</span>
          <select
            value={accountId ?? ""}
            onChange={(e) => setAccountId(e.target.value === "" ? null : Number(e.target.value))}
            className={fieldCls}
          >
            <option value="">默认账户</option>
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}（{a.type}）
              </option>
            ))}
          </select>
        </label>

        {/* 备注 */}
        <label className="block">
          <span className="text-sm text-ink-soft">备注（可选）</span>
          <input
            type="text"
            maxLength={200}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="如：午饭、地铁…"
            className={fieldCls}
          />
        </label>

        {error && (
          <p className="text-sm text-expense bg-expense-soft rounded-lg px-3 py-2 flex items-center gap-1.5">
            <CircleAlert size={14} className="shrink-0" /> {error}
          </p>
        )}

        <div className="flex gap-3 pt-1">
          <button
            type="submit"
            disabled={submitting}
            className="flex-1 bg-brand hover:bg-brand-strong disabled:opacity-50 text-white rounded-lg py-3 font-medium transition-colors"
          >
            {submitting ? "保存中…" : editing ? "保存修改" : "保存"}
          </button>
          <button
            type="button"
            onClick={onCancel}
            className="px-6 rounded-lg border border-line text-ink-soft hover:bg-hover transition-colors"
          >
            取消
          </button>
        </div>
      </form>
    </div>
  );
}

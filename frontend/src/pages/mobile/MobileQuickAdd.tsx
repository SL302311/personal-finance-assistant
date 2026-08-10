/** 移动端随手记账（八期 T4）：2 次点击内完成，保存后可连续记 */
import { useState } from "react";
import { Check, ListChecks } from "lucide-react";
import type { Account, CategoryInfo } from "../../types";
import { getRepository } from "../../repositories/financeRepository";
import { useToast } from "../../components/Toast";
import { localToday } from "../../utils";

interface Props {
  accounts: Account[];
  categories: CategoryInfo[];
  onSaved: () => void;
  onGoBills: () => void;
}

export default function MobileQuickAdd({ accounts, categories, onSaved, onGoBills }: Props) {
  const toast = useToast();
  const repo = getRepository();
  const [type, setType] = useState<"支出" | "收入">("支出");
  const [amount, setAmount] = useState("");
  const [catName, setCatName] = useState("");
  const [accountId, setAccountId] = useState<string>("");
  const [date, setDate] = useState(localToday());
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);

  const cats = categories.filter((c) => c.type === type);
  // 确保选中分类与当前类型匹配
  const effectiveCat = cats.find((c) => c.name === catName) ? catName : cats[0]?.name ?? "";

  const save = async (thenGoBills: boolean) => {
    const v = Number(amount);
    if (!amount || Number.isNaN(v) || v <= 0) {
      toast("请输入有效金额", "error");
      return;
    }
    if (!effectiveCat) {
      toast("请选择分类", "error");
      return;
    }
    setSaving(true);
    try {
      await repo.createBill({
        date,
        type,
        amount: v,
        category: effectiveCat,
        note: note.trim(),
        account_id: accountId ? Number(accountId) : null,
      });
      toast("已保存");
      // 连续记账：清空金额与备注，保留类型/分类/账户/日期
      setAmount("");
      setNote("");
      onSaved();
      if (thenGoBills) onGoBills();
    } catch (e) {
      toast(e instanceof Error ? e.message : "保存失败", "error");
    } finally {
      setSaving(false);
    }
  };

  const inputCls =
    "w-full rounded-lg border border-line px-3 py-2.5 text-base focus:outline-none focus:ring-2 focus:ring-brand/35 bg-canvas";

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-ink">记一笔</h1>

      {/* 收入 / 支出 切换 */}
      <div className="grid grid-cols-2 gap-2">
        {(["支出", "收入"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setType(t)}
            className={`py-2.5 rounded-lg text-base font-medium border ${
              type === t
                ? t === "支出"
                  ? "bg-expense/10 border-expense/40 text-expense"
                  : "bg-income/10 border-income/40 text-income"
                : "border-line text-ink-soft"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {/* 金额 */}
      <input
        type="number"
        inputMode="decimal"
        step="0.01"
        min="0"
        value={amount}
        onChange={(e) => setAmount(e.target.value)}
        placeholder="0.00"
        className={`${inputCls} text-2xl font-bold text-center tabular-nums`}
      />

      {/* 分类 */}
      <select
        value={effectiveCat}
        onChange={(e) => setCatName(e.target.value)}
        className={inputCls}
      >
        {cats.length === 0 && <option value="">（无分类）</option>}
        {cats.map((c) => (
          <option key={c.name} value={c.name}>
            {c.icon} {c.name}
          </option>
        ))}
      </select>

      {/* 账户 */}
      <select
        value={accountId}
        onChange={(e) => setAccountId(e.target.value)}
        className={inputCls}
      >
        <option value="">默认账户</option>
        {accounts.map((a) => (
          <option key={a.id} value={a.id}>
            {a.name}
          </option>
        ))}
      </select>

      {/* 日期 + 备注 */}
      <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className={inputCls} />
      <input
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="备注（可选）"
        className={inputCls}
      />

      <div className="grid grid-cols-2 gap-3 pt-2">
        <button
          onClick={() => save(false)}
          disabled={saving}
          className="py-3 rounded-lg bg-brand text-white font-semibold flex items-center justify-center gap-1.5 disabled:opacity-60"
        >
          <Check size={18} /> 保存并续记
        </button>
        <button
          onClick={() => save(true)}
          disabled={saving}
          className="py-3 rounded-lg border border-line text-ink-soft font-semibold flex items-center justify-center gap-1.5 disabled:opacity-60"
        >
          <ListChecks size={18} /> 保存并查看
        </button>
      </div>
    </div>
  );
}

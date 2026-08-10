/** 预算管理：月总预算 + 分类预算 + 使用率 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Target, X } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type { BudgetOverview, CategoryInfo } from "../types";
import { currentMonth, fmt, shiftMonth } from "../utils";

interface Props {
  categories: CategoryInfo[];
  dataVersion: number;
}

function ratioColor(ratio: number | null): string {
  if (ratio === null) return "bg-hover";
  if (ratio >= 100) return "bg-expense";
  if (ratio >= 80) return "bg-warn";
  return "bg-income-soft";
}

export default function Budget({ categories, dataVersion }: Props) {
  const toast = useToast();
  const [month, setMonth] = useState(currentMonth());
  const [data, setData] = useState<BudgetOverview | null>(null);
  const [editTotal, setEditTotal] = useState("");
  const [newCat, setNewCat] = useState("");
  const [newAmount, setNewAmount] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api.getBudgets(month);
      setData(r);
      setEditTotal(r.total_budget !== null ? String(r.total_budget) : "");
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [month, toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  /** 未设置分类预算的支出分类 */
  const remainCats = useMemo(() => {
    const used = new Set(data?.items.map((i) => i.category) ?? []);
    return categories.filter(
      (c) => c.active && c.type !== "收入" && !used.has(c.name)
    );
  }, [categories, data]);

  const saveTotal = async () => {
    const v = Number(editTotal);
    if (editTotal !== "" && (Number.isNaN(v) || v < 0)) {
      toast("请输入有效金额", "error");
      return;
    }
    try {
      const r = await api.setBudget({ month, category: null, amount: editTotal === "" ? 0 : v });
      setData(r);
      toast(editTotal === "" || v === 0 ? "已清除总预算" : "总预算已保存");
    } catch (e) {
      toast(e instanceof Error ? e.message : "保存失败", "error");
    }
  };

  const addCatBudget = async () => {
    const v = Number(newAmount);
    if (!newCat || Number.isNaN(v) || v <= 0) {
      toast("请选择分类并输入有效金额", "error");
      return;
    }
    try {
      const r = await api.setBudget({ month, category: newCat, amount: v });
      setData(r);
      setNewCat("");
      setNewAmount("");
      toast("分类预算已保存");
    } catch (e) {
      toast(e instanceof Error ? e.message : "保存失败", "error");
    }
  };

  const removeCatBudget = async (category: string) => {
    try {
      const r = await api.setBudget({ month, category, amount: 0 });
      setData(r);
      toast("已删除该分类预算");
    } catch (e) {
      toast(e instanceof Error ? e.message : "删除失败", "error");
    }
  };

  const inputCls =
    "rounded-lg border border-line px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand/35";

  return (
    <div className="space-y-4">
      {/* 月份切换 */}
      <div className="flex items-center justify-center gap-3">
        <button onClick={() => setMonth((m) => shiftMonth(m, -1))} className="w-9 h-9 rounded-full bg-panel  hover:bg-hover">
          ←
        </button>
        <span className="font-semibold text-ink text-lg w-28 text-center inline-flex items-center justify-center gap-1.5">
          <Target size={18} className="text-brand" /> {month}
        </span>
        <button onClick={() => setMonth((m) => shiftMonth(m, 1))} className="w-9 h-9 rounded-full bg-panel  hover:bg-hover">
          →
        </button>
      </div>

      {/* 总预算卡片 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <h2 className="font-semibold text-ink mb-3">月总预算</h2>
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="number"
            min="0"
            step="0.01"
            value={editTotal}
            onChange={(e) => setEditTotal(e.target.value)}
            placeholder="未设置"
            className={`${inputCls} w-40 text-lg font-semibold`}
          />
          <button onClick={saveTotal} className="bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium">
            保存
          </button>
          {data?.total_budget != null && (
            <span className="text-sm text-ink-soft">
              已花 ¥{fmt(data.total_spent)} / ¥{fmt(data.total_budget)}（剩余 ¥
              {fmt(Math.max(data.total_budget - data.total_spent, 0))}）
            </span>
          )}
        </div>

        {data?.total_ratio != null && (
          <div className="mt-4">
            <div className="flex justify-between text-sm mb-1">
              <span className={data.total_ratio >= 100 ? "text-expense font-semibold" : "text-ink-soft"}>
                {data.total_ratio >= 100 ? "已超支！" : "使用率"}
              </span>
              <span className={`font-semibold ${data.total_ratio >= 100 ? "text-expense" : "text-ink"}`}>
                {data.total_ratio}%
              </span>
            </div>
            <div className="h-3 bg-hover rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${ratioColor(data.total_ratio)}`}
                style={{ width: `${Math.min(data.total_ratio, 100)}%` }}
              />
            </div>
          </div>
        )}
      </section>

      {/* 分类预算 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <h2 className="font-semibold text-ink mb-4">分类预算</h2>

        {data && data.items.length > 0 ? (
          <ul className="space-y-4">
            {data.items.map((item) => (
              <li key={item.category}>
                <div className="flex items-center justify-between text-sm mb-1">
                  <span className="font-medium text-ink">
                    {item.icon} {item.category}
                    {item.ratio !== null && item.ratio >= 100 && (
                      <span className="ml-2 text-xs text-expense font-semibold">超支 {fmt(item.spent - item.budget)} 元</span>
                    )}
                  </span>
                  <span className="text-ink-soft">
                    ¥{fmt(item.spent)} / ¥{fmt(item.budget)}
                    <span className={`ml-2 font-semibold ${item.ratio !== null && item.ratio >= 100 ? "text-expense" : "text-ink"}`}>
                      {item.ratio ?? "—"}%
                    </span>
                    <button
                      onClick={() => removeCatBudget(item.category)}
                      className="ml-3 text-xs text-ink-faint hover:text-expense/80 inline-flex items-center"
                      title="删除该分类预算"
                    >
                      <X size={14} />
                    </button>
                  </span>
                </div>
                <div className="h-2.5 bg-hover rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${ratioColor(item.ratio)}`}
                    style={{ width: `${Math.min(item.ratio ?? 0, 100)}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-ink-faint text-sm mb-4">尚未设置分类预算</p>
        )}

        {/* 新增分类预算 */}
        <div className="flex flex-wrap items-center gap-2 mt-5 pt-4 border-t border-line">
          <select value={newCat} onChange={(e) => setNewCat(e.target.value)} className={inputCls}>
            <option value="">选择分类</option>
            {remainCats.map((c) => (
              <option key={c.id} value={c.name}>
                {c.icon} {c.name}
              </option>
            ))}
          </select>
          <input
            type="number"
            min="0.01"
            step="0.01"
            value={newAmount}
            onChange={(e) => setNewAmount(e.target.value)}
            placeholder="预算金额"
            className={`${inputCls} w-32`}
          />
          <button onClick={addCatBudget} className="bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium">
            + 添加
          </button>
        </div>
      </section>
    </div>
  );
}

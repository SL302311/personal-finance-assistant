/** 九期：净资产趋势图 - 基于后端快照 API */
import { useEffect, useState } from "react";
import { TrendingUp } from "lucide-react";
import { api } from "../api";

interface Snapshot {
  id: number;
  date: string;
  total_assets: number;
  credit_debt: number;
  net_worth: number;
  month_income: number;
  month_expense: number;
}

export default function NetWorthTrend() {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getNetWorthSnapshots(60)
      .then(setSnapshots)
      .catch((e) => setError(e instanceof Error ? e.message : "加载失败"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-center text-ink-faint py-16">加载中…</div>;
  if (error) return <div className="text-expense text-center py-16">{error}</div>;

  const latest = snapshots[snapshots.length - 1];
  const first = snapshots[0];
  const change = latest && first ? (latest.net_worth - first.net_worth).toFixed(2) : "—";

  return (
    <div className="space-y-6">
      <h1 className="text-lg font-semibold text-ink flex items-center gap-2">
        <TrendingUp size={20} className="text-brand" /> 净资产趋势
      </h1>

      {latest && (
        <div className="bg-panel border border-line rounded-lg p-5 grid grid-cols-4 gap-4">
          <div>
            <p className="text-xs text-ink-faint">当前净资产</p>
            <p className="text-xl font-bold tabular-nums text-ink">
              ¥{latest.net_worth.toFixed(2)}
            </p>
          </div>
          <div>
            <p className="text-xs text-ink-faint">总资产</p>
            <p className="text-lg font-semibold tabular-nums text-ink">
              ¥{latest.total_assets.toFixed(2)}
            </p>
          </div>
          <div>
            <p className="text-xs text-ink-faint">信用卡负债</p>
            <p className="text-lg font-semibold tabular-nums text-expense">
              ¥{latest.credit_debt.toFixed(2)}
            </p>
          </div>
          <div>
            <p className="text-xs text-ink-faint">快照期变动</p>
            <p className={`text-lg font-semibold tabular-nums ${Number(change) >= 0 ? "text-income" : "text-expense"}`}>
              {change.startsWith("-") ? "" : "+"}¥{change}
            </p>
          </div>
        </div>
      )}

      {snapshots.length === 0 ? (
        <div className="text-center text-ink-faint py-16">
          暂无快照数据。系统会在每日首次启动时自动生成。
        </div>
      ) : (
        <div className="bg-panel border border-line rounded-lg p-5">
          <h2 className="font-semibold text-ink mb-3 text-sm">趋势明细</h2>
          <div className="max-h-[400px] overflow-y-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-ink-soft border-b border-line">
                  <th className="pb-2 font-medium">日期</th>
                  <th className="pb-2 font-medium text-right">净资产</th>
                  <th className="pb-2 font-medium text-right">总资产</th>
                  <th className="pb-2 font-medium text-right">信用卡负债</th>
                  <th className="pb-2 font-medium text-right">月收入</th>
                  <th className="pb-2 font-medium text-right">月支出</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/70">
                {[...snapshots].reverse().map((s) => (
                  <tr key={s.id} className="hover:bg-hover/40">
                    <td className="py-2 text-ink font-mono text-xs">{s.date}</td>
                    <td className="py-2 text-right tabular-nums font-medium text-ink">{s.net_worth.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums text-ink-soft">{s.total_assets.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums text-expense">{s.credit_debt.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums text-income">{s.month_income.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums text-expense">{s.month_expense.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

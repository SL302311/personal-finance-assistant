/** 月度报表：收支复盘 + 每日趋势 + 分类占比 + 大额支出 */
import { useCallback, useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import { CategoryPie, DailyExpenseChart } from "../components/Charts";
import type { CategoryInfo, MonthlyReport } from "../types";
import { DEFAULT_ICON } from "../types";
import { currentMonth, fmt, shiftMonth } from "../utils";

interface Props {
  categories: CategoryInfo[];
  dataVersion: number;
}

export default function Reports({ categories, dataVersion }: Props) {
  const toast = useToast();
  const [month, setMonth] = useState(currentMonth());
  const [report, setReport] = useState<MonthlyReport | null>(null);

  const iconOf = (name: string) =>
    categories.find((c) => c.name === name)?.icon ?? DEFAULT_ICON;

  const load = useCallback(async () => {
    try {
      setReport(await api.getMonthlyReport(month));
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [month, toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  return (
    <div className="space-y-4">
      {/* 月份切换 */}
      <div className="flex items-center justify-center gap-3">
        <button onClick={() => setMonth((m) => shiftMonth(m, -1))} className="w-9 h-9 rounded-full bg-panel  hover:bg-hover">
          ←
        </button>
        <span className="font-semibold text-ink text-lg w-28 text-center inline-flex items-center justify-center gap-1.5">
          <BarChart3 size={18} className="text-brand" /> {month}
        </span>
        <button onClick={() => setMonth((m) => shiftMonth(m, 1))} className="w-9 h-9 rounded-full bg-panel  hover:bg-hover">
          →
        </button>
      </div>

      {/* 摘要卡片 */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card title="本月收入" value={report ? `¥ ${fmt(report.income)}` : "--"} accent="text-income" />
        <Card title="本月支出" value={report ? `¥ ${fmt(report.expense)}` : "--"} accent="text-expense" />
        <Card
          title="本月结余"
          value={report ? `¥ ${fmt(report.balance)}` : "--"}
          accent={report && report.balance >= 0 ? "text-brand" : "text-expense"}
        />
        <Card
          title="支出环比"
          value={
            report
              ? report.mom_pct === null
                ? "—"
                : `${report.mom_pct > 0 ? "↑" : "↓"} ${Math.abs(report.mom_pct)}%`
              : "--"
          }
          accent={report && (report.mom_pct ?? 0) > 0 ? "text-expense" : "text-income"}
          sub={report ? `上月支出 ¥${fmt(report.prev_expense)}` : undefined}
        />
      </section>

      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card title="日均消费" value={report ? `¥ ${fmt(report.daily_avg)}` : "--"} accent="text-ink" />
        <Card
          title="最大支出分类"
          value={
            report?.top_category
              ? `${iconOf(report.top_category.category)} ${report.top_category.category}`
              : "—"
          }
          accent="text-ink"
          sub={report?.top_category ? `¥${fmt(report.top_category.amount)}` : undefined}
        />
      </section>

      {/* 图表区 */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-panel rounded-lg p-5 ">
          <h2 className="font-semibold text-ink mb-2">每日支出</h2>
          <DailyExpenseChart data={report?.daily_trend ?? []} />
        </div>
        <div className="bg-panel rounded-lg p-5 ">
          <h2 className="font-semibold text-ink mb-2">支出分类占比</h2>
          <CategoryPie data={report?.category_stats ?? []} />
        </div>
      </section>

      {/* 大额支出 */}
      <section className="bg-panel rounded-lg p-5 ">
        <h2 className="font-semibold text-ink mb-3">大额支出 TOP{report?.large_expenses.length ?? 0}</h2>
        {!report || report.large_expenses.length === 0 ? (
          <p className="text-ink-faint text-sm py-4 text-center">本月暂无支出</p>
        ) : (
          <ul className="divide-y divide-line/70">
            {report.large_expenses.map((b, i) => (
              <li key={b.id} className="flex items-center py-3 gap-3">
                <span
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${
                    i === 0 ? "bg-rose-100 text-expense" : "bg-hover text-ink-soft"
                  }`}
                >
                  {i + 1}
                </span>
                <span className="text-xl">{iconOf(b.category)}</span>
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-ink">
                    {b.category}
                    {b.note && <span className="text-ink-faint text-sm ml-2">{b.note}</span>}
                  </p>
                  <p className="text-xs text-ink-faint">{b.date}</p>
                </div>
                <span className="font-semibold text-expense">-¥ {fmt(b.amount)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Card({
  title,
  value,
  accent,
  sub,
}: {
  title: string;
  value: string;
  accent: string;
  sub?: string;
}) {
  return (
    <div className="bg-panel rounded-lg p-5 ">
      <p className="text-sm text-ink-soft">{title}</p>
      <p className={`text-xl font-bold mt-1 ${accent}`}>{value}</p>
      {sub && <p className="text-xs text-ink-faint mt-0.5">{sub}</p>}
    </div>
  );
}

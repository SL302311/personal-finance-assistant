/** ECharts 图表组件：月度趋势 + 分类占比 + 每日支出（四期：按需注册；六期：品牌配色） */
import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart, LineChart, PieChart } from "echarts/charts";
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  GraphicComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { ECharts } from "echarts/core";
import type { EChartsOption } from "echarts"; // 仅类型，不进入运行时打包
import type { CategoryStat, DailyExpense, MonthlyTrend } from "../types";

// 只注册本应用用到的图表与组件
echarts.use([
  BarChart,
  LineChart,
  PieChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  GraphicComponent,
  CanvasRenderer,
]);

/** 通用 hook：初始化 ECharts 实例并随窗口缩放 */
function useEChart(buildOption: () => EChartsOption, deps: unknown[]) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<ECharts | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    chartRef.current = chart;
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    chartRef.current?.setOption(buildOption(), true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return ref;
}

/** 月度收支趋势图（柱状 + 折线） */
export function TrendChart({ data }: { data: MonthlyTrend[] }) {
  const ref = useEChart(
    () => ({
      tooltip: { trigger: "axis" },
      legend: { data: ["支出", "收入"], top: 0, textStyle: { color: "#5b6472" } },
      grid: { left: 8, right: 8, bottom: 0, top: 32, containLabel: true },
      xAxis: {
        type: "category",
        data: data.map((d) => d.month),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#e4e7ec" } },
        axisLabel: { color: "#5b6472" },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#eef1f3" } },
        axisLabel: { color: "#98a1b0" },
      },
      series: [
        {
          name: "支出",
          type: "bar",
          data: data.map((d) => Number(d.expense.toFixed(2))),
          itemStyle: { color: "#c2413b", borderRadius: [4, 4, 0, 0] },
          barMaxWidth: 26,
        },
        {
          name: "收入",
          type: "line",
          smooth: true,
          data: data.map((d) => Number(d.income.toFixed(2))),
          itemStyle: { color: "#16794c" },
          lineStyle: { width: 3 },
        },
      ],
    }),
    [data]
  );
  return <div ref={ref} className="w-full h-64" />;
}

/** 本月支出分类占比饼图 */
export function CategoryPie({ data }: { data: CategoryStat[] }) {
  const ref = useEChart(
    () => ({
      tooltip: { trigger: "item", formatter: "{b}: ¥{c} ({d}%)" },
      legend: { bottom: 0, icon: "circle", textStyle: { color: "#5b6472" } },
      series: [
        {
          type: "pie",
          radius: ["42%", "68%"],
          center: ["50%", "44%"],
          avoidLabelOverlap: true,
          itemStyle: { borderRadius: 6, borderColor: "#fff", borderWidth: 2 },
          label: { show: false },
          emphasis: { label: { show: true, fontWeight: "bold" } },
          data: data.map((d) => ({ name: d.category, value: Number(d.amount.toFixed(2)) })),
          color: ["#245b54", "#a66f2b", "#4e8d83", "#c2413b", "#3d6b99", "#8a5fa0", "#b7791f", "#5b6472"],
        },
      ],
      graphic:
        data.length === 0
          ? [
              {
                type: "text",
                left: "center",
                top: "middle",
                style: { text: "本月暂无支出", fill: "#98a1b0", fontSize: 14 },
              },
            ]
          : [],
    }),
    [data]
  );
  return <div ref={ref} className="w-full h-64" />;
}

/** 每日支出面积图（月度报表用） */
export function DailyExpenseChart({ data }: { data: DailyExpense[] }) {
  const ref = useEChart(
    () => ({
      tooltip: { trigger: "axis", formatter: "{b}<br/>支出：¥{c}" },
      grid: { left: 8, right: 8, bottom: 0, top: 16, containLabel: true },
      xAxis: {
        type: "category",
        data: data.map((d) => d.day.slice(8)), // 只显示日
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#e4e7ec" } },
        axisLabel: { color: "#5b6472" },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#eef1f3" } },
        axisLabel: { color: "#98a1b0" },
      },
      series: [
        {
          name: "支出",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 5,
          data: data.map((d) => Number(d.expense.toFixed(2))),
          itemStyle: { color: "#c2413b" },
          lineStyle: { width: 2.5 },
          areaStyle: {
            color: {
              type: "linear", x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: "rgba(194,65,59,0.22)" },
                { offset: 1, color: "rgba(194,65,59,0.02)" },
              ],
            },
          },
        },
      ],
    }),
    [data]
  );
  return <div ref={ref} className="w-full h-64" />;
}

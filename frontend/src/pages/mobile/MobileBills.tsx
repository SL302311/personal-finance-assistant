/** 移动端账单列表（八期 T4） */
import { useCallback, useEffect, useState } from "react";
import type { FinanceRepository } from "../../repositories/financeRepository";
import type { Bill, BillType } from "../../types";
import { useToast } from "../../components/Toast";
import { fmt } from "../../utils";

interface Props {
  repo: FinanceRepository;
  onChanged: () => void;
}

type Filter = "全部" | BillType;

export default function MobileBills({ repo, onChanged }: Props) {
  const toast = useToast();
  const [items, setItems] = useState<Bill[]>([]);
  const [filter, setFilter] = useState<Filter>("全部");

  const load = useCallback(async () => {
    try {
      const f = filter === "全部" ? {} : { type: filter };
      const page = await repo.getBills({ ...f, page: 1, page_size: 100 });
      setItems(page.items);
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [repo, filter, toast]);

  useEffect(() => {
    load();
  }, [load, onChanged]);

  const remove = async (b: Bill) => {
    if (!window.confirm(`删除这笔${b.type}？`)) return;
    try {
      await repo.deleteBill(b.id);
      toast("已删除");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "删除失败", "error");
    }
  };

  const filters: Filter[] = ["全部", "支出", "收入"];

  return (
    <div className="space-y-3">
      <h1 className="text-lg font-semibold text-ink">账单</h1>
      <div className="flex gap-2">
        {filters.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-full text-sm border ${
              filter === f ? "bg-brand text-white border-brand" : "border-line text-ink-soft"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {items.length === 0 ? (
        <p className="text-ink-faint text-sm py-10 text-center">暂无账单</p>
      ) : (
        <ul className="space-y-2">
          {items.map((b) => (
            <li
              key={b.id}
              className="flex items-center gap-3 bg-panel border border-line rounded-lg px-3 py-2.5"
            >
              <span className="text-lg">{b.category}</span>
              <div className="flex-1 min-w-0">
                <p className="text-sm text-ink truncate">{b.note || b.category}</p>
                <p className="text-xs text-ink-faint">{b.date}</p>
              </div>
              <span
                className={`font-semibold tabular-nums ${
                  b.type === "收入" ? "text-income" : "text-expense"
                }`}
              >
                {b.type === "收入" ? "+" : "-"}¥{fmt(b.amount)}
              </span>
              <button onClick={() => remove(b)} className="text-xs text-expense/70 ml-1">
                删
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

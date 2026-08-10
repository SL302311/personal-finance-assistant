/** 操作日志：批量编辑 / 规则应用 / 复制的审计与一键回滚 */
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type { OperationLog } from "../types";

const ACTION_LABEL: Record<string, { text: string; cls: string }> = {
  batch_update: { text: "批量修改", cls: "bg-brand-faint text-brand" },
  apply_auto_rule: { text: "规则应用", cls: "bg-income-soft text-income" },
  batch_duplicate: { text: "批量复制", cls: "bg-warn-soft text-warn" },
};

interface Props {
  dataVersion: number;
  onChanged: () => void;
}

export default function OperationLog({ dataVersion, onChanged }: Props) {
  const toast = useToast();
  const [logs, setLogs] = useState<OperationLog[]>([]);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setLogs(await api.getOperationLogs());
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  const rollback = async (log: OperationLog) => {
    if (!window.confirm(`确认回滚该操作？\n${log.summary}\n回滚后将还原被改动的数据。`)) return;
    try {
      await api.rollbackOperation(log.id);
      toast("已回滚");
      onChanged();
      load();
    } catch (e) {
      toast(e instanceof Error ? e.message : "回滚失败", "error");
    }
  };

  return (
    <div className="space-y-4">
      <section className="bg-panel rounded-lg border border-line p-6">
        <div className="flex items-center justify-between mb-1">
          <h2 className="font-semibold text-ink">操作日志</h2>
          <button
            onClick={load}
            disabled={loading}
            className="text-sm px-3 py-1.5 rounded-lg border border-line text-ink-soft hover:text-brand disabled:opacity-50"
          >
            {loading ? "刷新中…" : "↻ 刷新"}
          </button>
        </div>
        <p className="text-xs text-ink-faint mb-4">
          批量修改、规则自动归类、批量复制都会留痕，可一键回滚到操作前的状态。
        </p>

        {logs.length === 0 ? (
          <p className="text-ink-faint text-sm py-10 text-center">暂无操作记录</p>
        ) : (
          <ul className="divide-y divide-line/70">
            {logs.map((log) => {
              const meta = ACTION_LABEL[log.action] || { text: log.action, cls: "bg-hover text-ink-soft" };
              return (
                <li key={log.id} className="flex items-center gap-3 py-3">
                  <span className={`text-xs px-2 py-0.5 rounded-full whitespace-nowrap ${meta.cls}`}>
                    {meta.text}
                  </span>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-ink truncate">{log.summary}</p>
                    <p className="text-xs text-ink-faint">{log.created_at}</p>
                  </div>
                  <button
                    onClick={() => rollback(log)}
                    className="text-sm px-3 py-1.5 rounded-lg border border-expense/25 text-expense/80 hover:bg-expense-soft whitespace-nowrap"
                  >
                    ↩ 回滚
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

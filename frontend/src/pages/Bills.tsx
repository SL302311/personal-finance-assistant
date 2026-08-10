/** 账单页：筛选 / 搜索 / 分页 / 多选 / 批量编辑 / 对账（六期视觉重做） */
import { useCallback, useEffect, useState } from "react";
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Circle,
  Copy,
  ReceiptText,
  RotateCcw,
  Search,
  Trash2,
} from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type { Account, Bill, BillType, CategoryInfo } from "../types";
import { DEFAULT_ICON } from "../types";
import { fmt } from "../utils";
import { AccountIcon } from "../components/AccountIcon";

interface Props {
  categories: CategoryInfo[];
  accounts: Account[];
  dataVersion: number;
  onEdit: (bill: Bill) => void;
  onChanged: () => void;
}

const PAGE_SIZE = 10;

export default function Bills({ categories, accounts, dataVersion, onEdit, onChanged }: Props) {
  const toast = useToast();
  const iconOf = (name: string) =>
    categories.find((c) => c.name === name)?.icon ?? DEFAULT_ICON;
  const accOf = (id: number | null) =>
    id == null ? null : accounts.find((a) => a.id === id) ?? null;

  // 筛选条件
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [type, setType] = useState<BillType | "">("");
  const [category, setCategory] = useState("");
  const [accountId, setAccountId] = useState<number | "">("");
  const [reviewed, setReviewed] = useState<"" | "0" | "1">(""); // 四期：对账筛选
  const [keyword, setKeyword] = useState("");
  const [page, setPage] = useState(1);

  // 数据
  const [bills, setBills] = useState<Bill[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);

  // 批量选择
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [confirmBatch, setConfirmBatch] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [busyBatch, setBusyBatch] = useState(false);
  // 四期增强：批量复制可指定目标账户 / 日期（空 = 沿用源账单）
  const [dupAccount, setDupAccount] = useState("");
  const [dupDate, setDupDate] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const r = await api.getBills({
        start: start || undefined,
        end: end || undefined,
        type: (type || undefined) as BillType | undefined,
        category: category || undefined,
        account_id: accountId ? Number(accountId) : undefined,
        reviewed: reviewed === "" ? undefined : reviewed === "1",
        keyword: keyword || undefined,
        page,
        page_size: PAGE_SIZE,
      });
      setBills(r.items);
      setTotal(r.total);
      setSelected(new Set());
      setConfirmBatch(false);
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    } finally {
      setLoading(false);
    }
  }, [start, end, type, category, accountId, reviewed, keyword, page, toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const resetFilters = () => {
    setStart("");
    setEnd("");
    setType("");
    setCategory("");
    setAccountId("");
    setReviewed("");
    setKeyword("");
    setPage(1);
  };

  const toggleAll = () => {
    setSelected((s) =>
      s.size === bills.length ? new Set() : new Set(bills.map((b) => b.id))
    );
  };

  const toggleOne = (id: number) => {
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  };

  // 单条切换对账状态
  const toggleReviewed = async (b: Bill) => {
    try {
      await api.batchUpdateBills({ ids: [b.id], reviewed: !b.reviewed });
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  // 批量改分类 / 账户 / 对账
  const runBatchUpdate = async (payload: {
    category?: string | null;
    account_id?: number | null;
    reviewed?: boolean | null;
  }) => {
    setBusyBatch(true);
    try {
      const r = await api.batchUpdateBills({ ids: [...selected], ...payload });
      toast(`已更新 ${r.updated} 条`);
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "批量更新失败", "error");
    } finally {
      setBusyBatch(false);
    }
  };

  const runBatchDuplicate = async () => {
    setBusyBatch(true);
    try {
      const r = await api.batchDuplicateBills(
        [...selected],
        true,
        dupAccount ? Number(dupAccount) : null,
        dupDate || null,
      );
      toast(`已复制 ${r.created} 条`);
      setDupAccount("");
      setDupDate("");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "批量复制失败", "error");
    } finally {
      setBusyBatch(false);
    }
  };

  const doBatchDelete = async () => {
    try {
      const r = await api.batchDeleteBills([...selected]);
      toast(`已删除 ${r.deleted} 条账单`);
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "批量删除失败", "error");
    }
  };

  const doDelete = async (id: number) => {
    try {
      await api.deleteBill(id);
      toast("已删除");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "删除失败", "error");
    } finally {
      setDeletingId(null);
    }
  };

  const inputCls =
    "rounded-lg border border-line px-2.5 py-1.5 text-sm bg-panel text-ink focus:outline-none focus:ring-2 focus:ring-brand/35 focus:border-brand/50";

  return (
    <div className="space-y-4">
      {/* 筛选栏 */}
      <div className="bg-panel rounded-lg border border-line p-4 flex flex-wrap items-center gap-2">
        <input type="date" value={start} onChange={(e) => { setStart(e.target.value); setPage(1); }} className={inputCls} />
        <span className="text-ink-faint text-sm">至</span>
        <input type="date" value={end} onChange={(e) => { setEnd(e.target.value); setPage(1); }} className={inputCls} />
        <select value={type} onChange={(e) => { setType(e.target.value as BillType | ""); setPage(1); }} className={inputCls}>
          <option value="">全部类型</option>
          <option value="支出">支出</option>
          <option value="收入">收入</option>
        </select>
        <select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} className={inputCls}>
          <option value="">全部分类</option>
          {categories.map((c) => (
            <option key={c.id} value={c.name}>
              {c.icon} {c.name}
            </option>
          ))}
        </select>
        <select value={accountId} onChange={(e) => { setAccountId(e.target.value as number | ""); setPage(1); }} className={inputCls}>
          <option value="">全部账户</option>
          {accounts.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>
        {/* 四期：对账状态筛选 */}
        <select value={reviewed} onChange={(e) => { setReviewed(e.target.value as "" | "0" | "1"); setPage(1); }} className={inputCls}>
          <option value="">全部对账</option>
          <option value="0">未对账</option>
          <option value="1">已对账</option>
        </select>
        <div className="relative flex-1 min-w-[150px]">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-faint pointer-events-none" />
          <input
            type="search"
            placeholder="搜索备注/分类"
            value={keyword}
            onChange={(e) => { setKeyword(e.target.value); setPage(1); }}
            className={`${inputCls} w-full pl-8`}
          />
        </div>
        <button
          onClick={resetFilters}
          className="flex items-center gap-1 text-sm text-ink-soft hover:text-ink px-2 py-1.5 rounded-lg hover:bg-hover transition-colors"
        >
          <RotateCcw size={13} /> 重置
        </button>
      </div>

      {/* 批量操作栏（四期） */}
      {selected.size > 0 && (
        <div className="bg-brand-faint border border-brand/25 rounded-lg px-4 py-3 space-y-2.5 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-brand font-medium">已选 {selected.size} 条</span>
            <button onClick={() => setSelected(new Set())} className="text-brand/80 hover:underline text-xs">取消选择</button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {/* 批量改分类 */}
            <select
              id="batch-cat"
              defaultValue=""
              className={inputCls}
              onChange={(e) => {
                const v = e.target.value;
                if (v) { runBatchUpdate({ category: v }); e.target.value = ""; }
              }}
            >
              <option value="">批量改分类…</option>
              {categories.map((c) => (
                <option key={c.id} value={c.name}>{c.icon} {c.name}</option>
              ))}
            </select>
            {/* 批量改账户 */}
            <select
              id="batch-acc"
              defaultValue=""
              className={inputCls}
              onChange={(e) => {
                const v = e.target.value;
                if (v) { runBatchUpdate({ account_id: Number(v) }); e.target.value = ""; }
              }}
            >
              <option value="">批量改账户…</option>
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
            <button
              disabled={busyBatch}
              onClick={() => runBatchUpdate({ reviewed: true })}
              className="bg-income hover:bg-income/90 disabled:opacity-50 text-white rounded-lg px-3 py-1.5 text-xs"
            >
              标记已对账
            </button>
            <button
              disabled={busyBatch}
              onClick={() => runBatchUpdate({ reviewed: false })}
              className="bg-warn hover:bg-warn/90 disabled:opacity-50 text-white rounded-lg px-3 py-1.5 text-xs"
            >
              标记未对账
            </button>
            <span className="inline-flex items-center gap-1.5">
              <select
                value={dupAccount}
                onChange={(e) => setDupAccount(e.target.value)}
                className={inputCls}
                title="复制到账户（默认沿用源账户）"
              >
                <option value="">复制→沿用账户</option>
                {accounts.map((a) => (
                  <option key={a.id} value={a.id}>{a.name}</option>
                ))}
              </select>
              <input
                type="date"
                value={dupDate}
                onChange={(e) => setDupDate(e.target.value)}
                className={inputCls}
                title="复制到日期（默认沿用源日期）"
              />
              <button
                disabled={busyBatch}
                onClick={runBatchDuplicate}
                className="flex items-center gap-1 bg-brand hover:bg-brand-strong disabled:opacity-50 text-white rounded-lg px-3 py-1.5 text-xs"
              >
                <Copy size={12} /> 复制所选
              </button>
            </span>
            {confirmBatch ? (
              <span className="inline-flex gap-2">
                <button onClick={doBatchDelete} className="bg-expense hover:bg-expense/90 text-white rounded-lg px-3 py-1.5 text-xs">
                  确认删除 {selected.size} 条
                </button>
                <button onClick={() => setConfirmBatch(false)} className="text-ink-soft hover:text-ink text-xs">取消</button>
              </span>
            ) : (
              <button
                disabled={busyBatch}
                onClick={() => setConfirmBatch(true)}
                className="flex items-center gap-1 text-expense hover:text-expense/80 font-medium disabled:opacity-50"
              >
                <Trash2 size={13} /> 批量删除
              </button>
            )}
          </div>
        </div>
      )}

      {/* 表格 */}
      <div className="bg-panel rounded-lg border border-line overflow-hidden">
        <div className="px-5 py-3.5 border-b border-line flex items-center justify-between">
          <h2 className="font-semibold text-ink flex items-center gap-1.5">
            <ReceiptText size={16} className="text-brand" /> 账单列表
          </h2>
          <span className="text-sm text-ink-faint">
            共 {total} 条 · 第 {page}/{totalPages} 页{loading && " · 加载中…"}
          </span>
        </div>

        {bills.length === 0 ? (
          <p className="text-ink-faint text-sm py-10 text-center">
            {loading ? "加载中…" : "没有符合条件的账单"}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-ink-soft bg-canvas/70 border-b border-line">
                  <th className="pl-5 pr-2 py-2.5 w-10">
                    <input
                      type="checkbox"
                      checked={selected.size === bills.length && bills.length > 0}
                      onChange={toggleAll}
                      className="accent-brand"
                    />
                  </th>
                  <th className="px-3 py-2.5 font-medium">日期</th>
                  <th className="px-3 py-2.5 font-medium">分类</th>
                  <th className="px-3 py-2.5 font-medium">账户</th>
                  <th className="px-3 py-2.5 font-medium text-center">对账</th>
                  <th className="px-3 py-2.5 font-medium">类型</th>
                  <th className="px-3 py-2.5 font-medium text-right">金额</th>
                  <th className="px-3 py-2.5 font-medium">备注</th>
                  <th className="px-3 py-2.5 font-medium text-center">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/70">
                {bills.map((b) => {
                  const acc = accOf(b.account_id);
                  return (
                    <tr
                      key={b.id}
                      className={`h-[42px] transition-colors hover:bg-hover/60 ${
                        selected.has(b.id) ? "bg-brand-faint" : ""
                      }`}
                    >
                      <td className="pl-5 pr-2 py-2">
                        <input
                          type="checkbox"
                          checked={selected.has(b.id)}
                          onChange={() => toggleOne(b.id)}
                          className="accent-brand"
                        />
                      </td>
                      <td className="px-3 py-2 text-ink-soft whitespace-nowrap tabular-nums">{b.date}</td>
                      <td className="px-3 py-2 whitespace-nowrap text-ink">
                        {iconOf(b.category)} {b.category}
                      </td>
                      <td className="px-3 py-2 whitespace-nowrap text-ink-soft">
                        {acc ? (
                          <span className="inline-flex items-center gap-1.5">
                            <AccountIcon type={acc.type} size={13} className="text-brand/70" /> {acc.name}
                          </span>
                        ) : (
                          "默认账户"
                        )}
                      </td>
                      <td className="px-3 py-2 whitespace-nowrap text-center">
                        <button
                          onClick={() => toggleReviewed(b)}
                          title={b.reviewed ? "已对账，点击取消" : "未对账，点击标记"}
                          className={`w-6 h-6 rounded-full inline-flex items-center justify-center ${
                            b.reviewed
                              ? "bg-income-soft text-income"
                              : "bg-hover text-ink-faint hover:text-ink-soft"
                          }`}
                        >
                          {b.reviewed ? <Check size={13} strokeWidth={2.5} /> : <Circle size={11} />}
                        </button>
                      </td>
                      <td className="px-3 py-2">
                        <span
                          className={`px-2 py-0.5 rounded text-xs font-medium ${
                            b.type === "收入"
                              ? "bg-income-soft text-income"
                              : "bg-expense-soft text-expense"
                          }`}
                        >
                          {b.type}
                        </span>
                      </td>
                      <td
                        className={`px-3 py-2 text-right font-semibold whitespace-nowrap tabular-nums ${
                          b.type === "收入" ? "text-income" : "text-expense"
                        }`}
                      >
                        {b.type === "收入" ? "+" : "-"}¥ {fmt(b.amount)}
                      </td>
                      <td className="px-3 py-2 text-ink-soft max-w-[180px] truncate">{b.note || "—"}</td>
                      <td className="px-3 py-2 text-center whitespace-nowrap">
                        {deletingId === b.id ? (
                          <span className="inline-flex gap-2">
                            <button
                              onClick={() => doDelete(b.id)}
                              className="text-white bg-expense hover:bg-expense/90 rounded px-2 py-1 text-xs"
                            >
                              确认删除
                            </button>
                            <button onClick={() => setDeletingId(null)} className="text-ink-soft hover:text-ink text-xs">
                              取消
                            </button>
                          </span>
                        ) : (
                          <span className="inline-flex gap-3">
                            <button onClick={() => onEdit(b)} className="text-brand hover:text-brand-strong">
                              编辑
                            </button>
                            <button onClick={() => setDeletingId(b.id)} className="text-expense/80 hover:text-expense">
                              删除
                            </button>
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* 分页 */}
        {totalPages > 1 && (
          <div className="px-5 py-3 border-t border-line flex items-center justify-center gap-2 text-sm">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="flex items-center gap-0.5 px-3 py-1.5 rounded-lg border border-line disabled:opacity-40 hover:bg-hover transition-colors"
            >
              <ChevronLeft size={14} /> 上一页
            </button>
            <span className="text-ink-soft px-2 tabular-nums">
              {page} / {totalPages}
            </span>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="flex items-center gap-0.5 px-3 py-1.5 rounded-lg border border-line disabled:opacity-40 hover:bg-hover transition-colors"
            >
              下一页 <ChevronRight size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

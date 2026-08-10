/** 九期：智能导入中心 — 上传 CSV / 支付宝 / 微信流水，预览候选账单并确认导入 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Download, FileUp, Upload, WandSparkles } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";

interface Candidate {
  date: string;
  type: string;
  amount: number;
  category: string;
  note: string;
  account_name?: string;
  confidence?: string;
}

export default function ImportCenter() {
  const toast = useToast();
  const fileRef = useRef<HTMLInputElement>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [edits, setEdits] = useState<Record<number, Partial<Candidate>>>({});
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [loading, setLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [result, setResult] = useState<{ imported: number; errors: string[] } | null>(null);

  // 十期：加载账户列表供选择
  const [accounts, setAccounts] = useState<{ id: number; name: string }[]>([]);
  useEffect(() => {
    api.getAccounts().then((accts) => setAccounts(accts)).catch(() => {});
  }, []);

  const handleFile = useCallback(async (file: File) => {
    setLoading(true);
    setResult(null);
    setCandidates([]);
    setSelected(new Set());
    try {
      const resp = await api.parseImportFile(file);
      const items = resp.candidates as Candidate[];
      setCandidates(items);
      // 默认全选
      setSelected(new Set(items.map((_, i) => i)));
      // 去重检测：同日期+同金额+同备注视为重复，标记为灰色
      toast(`解析完成，共 ${resp.total} 条候选账单`);
    } catch (e) {
      toast(e instanceof Error ? e.message : "解析失败", "error");
    } finally {
      setLoading(false);
    }
    if (fileRef.current) fileRef.current.value = "";
  }, [toast]);

  const toggleRow = (idx: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      return next;
    });
  };

  const doImport = async () => {
    const toImport = candidates
      .map((c, i) => ({ ...c, ...(edits[i] ?? {}), originalIndex: i }))
      .filter((_, i) => selected.has(i));
    if (toImport.length === 0) { toast("未选择任何账单", "error"); return; }
    setImporting(true);
    try {
      const r = await api.confirmImport(toImport);
      setResult(r);
      toast(`导入完成：${r.imported} 条`);
      if (r.errors.length > 0) toast(`错误 ${r.errors.length} 条`, "error");
    } catch (e) {
      toast(e instanceof Error ? e.message : "导入失败", "error");
    } finally {
      setImporting(false);
    }
  };

  const sectionCls = "bg-panel rounded-lg border border-line p-6";
  const h2Cls = "font-semibold text-ink mb-4 flex items-center gap-1.5";

  return (
    <div className="space-y-6">
      <h1 className="text-lg font-semibold text-ink">导入中心</h1>

      <section className={sectionCls}>
        <h2 className={h2Cls}>
          <Upload size={16} className="text-brand" /> 上传文件
        </h2>
        <p className="text-sm text-ink-faint mb-3">
          支持 CSV 标准格式（表头：日期,类型,金额,分类,备注,账户），以及支付宝/微信支付账单文本。
          上传后系统自动解析并给出候选账单，确认后统一入账。
        </p>
        <label
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium cursor-pointer transition-colors ${
            loading ? "bg-ink-faint text-white" : "bg-brand hover:bg-brand-strong text-white"
          }`}
        >
          <FileUp size={15} /> {loading ? "解析中…" : "选择文件上传"}
          <input
            ref={fileRef}
            type="file"
            accept=".csv,.txt,.json,text/csv,text/plain"
            className="hidden"
            disabled={loading}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleFile(f);
            }}
          />
        </label>
      </section>

      {candidates.length > 0 && (
        <section className={sectionCls}>
          <h2 className={h2Cls}>
            <WandSparkles size={16} className="text-brand" /> 候选账单（{candidates.length} 条）
          </h2>
          <div className="max-h-[400px] overflow-y-auto border border-line rounded-lg">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-ink-soft bg-canvas/70 border-b border-line sticky top-0">
                  <th className="px-2 py-2 w-8">
                    <input
                      type="checkbox"
                      checked={selected.size === candidates.length}
                      onChange={() => {
                        if (selected.size === candidates.length) setSelected(new Set());
                        else setSelected(new Set(candidates.map((_, i) => i)));
                      }}
                      className="accent-brand"
                    />
                  </th>
                  <th className="px-2 py-2 font-medium">日期</th>
                  <th className="px-2 py-2 font-medium">类型</th>
                  <th className="px-2 py-2 font-medium text-right">金额</th>
                  <th className="px-2 py-2 font-medium">分类</th>
                  <th className="px-2 py-2 font-medium">账户</th>
                  <th className="px-2 py-2 font-medium">备注</th>
                  <th className="px-2 py-2 font-medium">可信度</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/70">
                {candidates.map((c, i) => {
                  const isDuplicate = i > 0 && candidates.slice(0, i).some(
                    (p) => p.date === c.date && p.amount === c.amount && p.note === c.note
                  );
                  return (
                  <tr key={i} className={`hover:bg-hover/40 ${!selected.has(i) ? "opacity-40" : ""} ${isDuplicate ? "bg-warn-soft/30" : ""}`}>
                    <td className="px-2 py-2">
                      <input
                        type="checkbox"
                        checked={selected.has(i)}
                        onChange={() => toggleRow(i)}
                        className="accent-brand"
                      />
                    </td>
                    <td className="px-2 py-2 text-ink font-mono text-xs">{c.date}</td>
                    <td className={`px-2 py-2 text-xs font-medium ${c.type === "收入" ? "text-income" : "text-expense"}`}>{c.type}</td>
                    <td className={`px-2 py-2 text-right tabular-nums text-xs font-medium ${c.type === "收入" ? "text-income" : "text-expense"}`}>{c.amount.toFixed(2)}</td>
                    <td className="px-2 py-2">
                      <select
                        value={edits[i]?.category ?? c.category}
                        onChange={(e) => setEdits((p) => ({ ...p, [i]: { ...p[i], category: e.target.value } }))}
                        className="text-xs rounded border border-line px-1 py-0.5 bg-canvas max-w-[80px]"
                        onClick={(e) => e.stopPropagation()}
                      >
                        {["餐饮", "交通", "购物", "娱乐", "工资", "其他"].map((cat) => (
                          <option key={cat} value={cat}>{cat}</option>
                        ))}
                      </select>
                      {c.confidence === "high" && <span className="text-income text-[10px] ml-1">✓</span>}
                    </td>
                    <td className="px-2 py-2">
                      <select
                        value={edits[i]?.account_name ?? c.account_name ?? ""}
                        onChange={(e) => setEdits((p) => ({ ...p, [i]: { ...p[i], account_name: e.target.value } }))}
                        className="text-xs rounded border border-line px-1 py-0.5 bg-canvas max-w-[90px]"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <option value="">默认</option>
                        {accounts.map((a) => (
                          <option key={a.id} value={a.name}>{a.name}</option>
                        ))}
                      </select>
                    </td>
                    <td className="px-2 py-2 text-ink-faint text-xs max-w-[160px] truncate">{c.note}</td>
                    <td className="px-2 py-2 text-xs">
                      {c.confidence === "high" ? <span className="text-income">高</span> : <span className="text-ink-faint">低</span>}
                      {isDuplicate && <span className="ml-1 text-warn text-[10px]">重复</span>}
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="flex gap-2 mt-4">
            <button
              onClick={doImport}
              disabled={importing || selected.size === 0}
              className="flex items-center gap-1.5 bg-brand hover:bg-brand-strong disabled:opacity-50 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
            >
              <Download size={15} /> {importing ? "导入中…" : `导入已选 ${selected.size} 条`}
            </button>
            <button
              onClick={() => { setCandidates([]); setSelected(new Set()); setEdits({}); setResult(null); }}
              className="rounded-lg border border-line px-4 py-2 text-sm text-ink-soft hover:bg-hover transition-colors"
            >
              清空
            </button>
            <button
              onClick={() => {
                if (selected.size === candidates.length) setSelected(new Set());
                else setSelected(new Set(candidates.map((_, i) => i)));
              }}
              className="rounded-lg border border-line px-3 py-2 text-xs text-ink-soft hover:bg-hover transition-colors"
            >
              {selected.size === candidates.length ? "取消全选" : `全选（${candidates.length}）`}
            </button>
          </div>
          {result && (
            <div className="mt-4 rounded-lg bg-canvas/70 border border-line p-4 text-sm space-y-1">
              <p className="text-ink">
                成功导入 <b className="text-income">{result.imported}</b> 条
                {result.errors.length > 0 && (
                  <> · 错误 <b className="text-expense">{result.errors.length}</b> 条</>
                )}
              </p>
              {result.errors.length > 0 && (
                <ul className="text-expense text-xs list-disc pl-5 max-h-24 overflow-y-auto">
                  {result.errors.map((e, i) => <li key={i}>{e}</li>)}
                </ul>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}

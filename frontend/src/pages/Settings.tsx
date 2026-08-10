/** 设置：分类管理 + CSV 导入导出 + 数据备份/恢复 + 关于/更新（六期重做） */
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Archive,
  Database,
  Download,
  FileUp,
  Info,
  RefreshCw,
  Tags,
  Upload,
} from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type {
  AboutInfo,
  BackupItem,
  CategoryInfo,
  CategoryType,
  ImportResult,
  UpdateCheckResult,
} from "../types";

interface Props {
  dataVersion: number;
  onChanged: () => void;
}

function fmtSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${bytes} B`;
}

export default function Settings({ dataVersion, onChanged }: Props) {
  const toast = useToast();
  const [cats, setCats] = useState<CategoryInfo[]>([]);
  const [newName, setNewName] = useState("");
  const [newType, setNewType] = useState<CategoryType>("支出");
  const [newIcon, setNewIcon] = useState("📦");
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // ---- 六期：备份 / 恢复 / 关于 / 更新 ----
  const [backups, setBackups] = useState<BackupItem[]>([]);
  const [about, setAbout] = useState<AboutInfo | null>(null);
  const [backingUp, setBackingUp] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [checkingUpdate, setCheckingUpdate] = useState(false);
  const [updateInfo, setUpdateInfo] = useState<UpdateCheckResult | null>(null);
  const restoreRef = useRef<HTMLInputElement>(null);
  // ---- 九期：同步中心 ----
  const [syncResult, setSyncResult] = useState<{ imported: number; updated: number; skipped: number } | null>(null);
  const [syncing, setSyncing] = useState(false);
  const syncImportRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      setCats(await api.getCategories(true)); // 含停用分类
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [toast]);

  const loadData = useCallback(async () => {
    try {
      const [b, a] = await Promise.all([api.getBackups(), api.getAbout()]);
      setBackups(b.items);
      setAbout(a);
    } catch {
      /* 数据区加载失败静默（不影响分类管理） */
    }
  }, []);

  useEffect(() => {
    load();
    loadData();
  }, [load, loadData, dataVersion]);

  const addCategory = async () => {
    if (!newName.trim()) {
      toast("请输入分类名称", "error");
      return;
    }
    try {
      await api.createCategory({ name: newName.trim(), type: newType, icon: newIcon || "📦" });
      toast("分类已添加");
      setNewName("");
      setNewIcon("📦");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "添加失败", "error");
    }
  };

  const toggleActive = async (c: CategoryInfo) => {
    try {
      if (c.active) {
        const r = await api.deleteCategory(c.id);
        toast(r.result === "deleted" ? "分类已删除" : "分类已停用");
      } else {
        await api.updateCategory(c.id, { active: true });
        toast("分类已启用");
      }
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  const handleImport = async (file: File) => {
    setImporting(true);
    setImportResult(null);
    try {
      const r = await api.importCsv(file);
      setImportResult(r);
      toast(`导入完成：新增 ${r.imported} 条，跳过 ${r.skipped} 条重复`);
      if (r.imported > 0) onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "导入失败", "error");
    } finally {
      setImporting(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  // ---- 六期动作 ----
  const doBackup = async () => {
    setBackingUp(true);
    try {
      const r = await api.createBackup();
      toast(`备份成功：${r.name}（${fmtSize(r.size)}）`);
      loadData();
    } catch (e) {
      toast(e instanceof Error ? e.message : "备份失败", "error");
    } finally {
      setBackingUp(false);
    }
  };

  const doRestore = async (file: File) => {
    if (!window.confirm(`确定用「${file.name}」覆盖当前账本吗？\n恢复前会自动备份当前数据。`)) {
      if (restoreRef.current) restoreRef.current.value = "";
      return;
    }
    setRestoring(true);
    try {
      await api.restoreFromFile(file);
      toast("恢复成功，数据已刷新");
      onChanged();
      loadData();
    } catch (e) {
      toast(e instanceof Error ? e.message : "恢复失败", "error");
    } finally {
      setRestoring(false);
      if (restoreRef.current) restoreRef.current.value = "";
    }
  };

  // ---- 九期：同步中心 ----
  const handleSyncExport = async () => {
    try {
      const pkg = await api.syncExport();
      const blob = new Blob([JSON.stringify(pkg, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `finance-sync-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast("同步包已导出");
    } catch (e) {
      toast(e instanceof Error ? e.message : "导出失败", "error");
    }
  };

  const handleSyncImport = async (file: File) => {
    setSyncing(true);
    setSyncResult(null);
    try {
      const text = await file.text();
      const pkg = JSON.parse(text);
      // 十期 T2+T3：先预览，确认后再自动备份+导入
      const preview = await api.syncPreview(pkg);
      const msg = `预览结果：新增 ${preview.imported} 条 · 更新 ${preview.updated} 条 · 跳过 ${preview.skipped} 条\n\n导入前会自动备份当前账本。确定继续？`;
      if (!window.confirm(msg)) {
        setSyncing(false);
        if (syncImportRef.current) syncImportRef.current.value = "";
        return;
      }
      // 自动备份
      const backup = await api.createBackup();
      toast(`已自动备份：${backup.name}`);
      // 正式导入
      const result = await api.syncImport(pkg);
      setSyncResult(result);
      toast(`导入完成：新增 ${result.imported} / 更新 ${result.updated} / 跳过 ${result.skipped}`);
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "导入失败，请检查文件格式", "error");
    } finally {
      setSyncing(false);
    }
    if (syncImportRef.current) syncImportRef.current.value = "";
  };

  const doCheckUpdate = async () => {
    setCheckingUpdate(true);
    setUpdateInfo(null);
    try {
      setUpdateInfo(await api.checkUpdate());
    } catch (e) {
      toast(e instanceof Error ? e.message : "检查更新失败", "error");
    } finally {
      setCheckingUpdate(false);
    }
  };

  const inputCls =
    "rounded-lg border border-line px-3 py-2 text-sm bg-panel text-ink focus:outline-none focus:ring-2 focus:ring-brand/35 focus:border-brand/50";
  const sectionCls = "bg-panel rounded-lg border border-line p-6";
  const h2Cls = "font-semibold text-ink mb-4 flex items-center gap-1.5";

  return (
    <div className="space-y-4">
      {/* 分类管理 */}
      <section className={sectionCls}>
        <h2 className={h2Cls}>
          <Tags size={16} className="text-brand" /> 分类管理
        </h2>

        <ul className="divide-y divide-line/70">
          {cats.map((c) => (
            <li key={c.id} className="flex items-center py-2.5 gap-3">
              <span className="text-xl w-9 h-9 flex items-center justify-center bg-brand-faint rounded-lg">
                {c.icon}
              </span>
              <div className="flex-1">
                <span className={`font-medium ${c.active ? "text-ink" : "text-ink-faint line-through"}`}>
                  {c.name}
                </span>
                <span className="ml-2 text-xs px-1.5 py-0.5 rounded bg-hover text-ink-soft">
                  {c.type}
                </span>
                {c.builtin && (
                  <span className="ml-1 text-xs px-1.5 py-0.5 rounded bg-brand-soft text-brand">内置</span>
                )}
                {!c.active && (
                  <span className="ml-1 text-xs px-1.5 py-0.5 rounded bg-line text-ink-soft">已停用</span>
                )}
              </div>
              <button
                onClick={() => toggleActive(c)}
                className={`text-sm px-3 py-1 rounded-lg border transition-colors ${
                  c.active
                    ? "border-line text-ink-soft hover:text-expense hover:border-expense/30"
                    : "border-income/30 text-income hover:bg-income-soft"
                }`}
              >
                {c.active ? "停用/删除" : "启用"}
              </button>
            </li>
          ))}
        </ul>

        {/* 新增分类 */}
        <div className="flex flex-wrap items-center gap-2 mt-4 pt-4 border-t border-line">
          <input
            type="text"
            maxLength={8}
            value={newIcon}
            onChange={(e) => setNewIcon(e.target.value)}
            className={`${inputCls} w-16 text-center`}
            title="图标（emoji）"
          />
          <input
            type="text"
            maxLength={20}
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="分类名称"
            className={`${inputCls} w-36`}
          />
          <select value={newType} onChange={(e) => setNewType(e.target.value as CategoryType)} className={inputCls}>
            <option value="支出">支出</option>
            <option value="收入">收入</option>
            <option value="通用">通用</option>
          </select>
          <button
            onClick={addCategory}
            className="bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
          >
            新增分类
          </button>
        </div>
        <p className="text-xs text-ink-faint mt-2">
          内置分类与被历史账单引用的分类不会被真正删除，只会停用。
        </p>
      </section>

      {/* CSV 导入导出 */}
      <section className={sectionCls}>
        <h2 className={h2Cls}>
          <FileUp size={16} className="text-brand" /> CSV 导入导出
        </h2>
        <div className="flex flex-wrap gap-3">
          <a
            href={api.exportCsvUrl()}
            download
            className="flex items-center gap-1.5 bg-income hover:bg-income/90 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
          >
            <Download size={15} /> 导出全部账单 CSV
          </a>
          <label
            className={`flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium cursor-pointer text-white transition-colors ${
              importing ? "bg-ink-faint" : "bg-brand hover:bg-brand-strong"
            }`}
          >
            <Upload size={15} /> {importing ? "导入中…" : "导入 CSV"}
            <input
              ref={fileRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              disabled={importing}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleImport(f);
              }}
            />
          </label>
        </div>
        <p className="text-xs text-ink-faint mt-2">
          CSV 表头须为：日期,类型,金额,分类,备注,账户（UTF-8 或 GBK 编码）。「账户」列可省略——
          省略时账单归入默认账户；导入按「日期+类型+金额+分类+备注+账户」六元组判重，重复行自动跳过。
          导入的账单默认标记为未对账，并自动套用自动分类规则。
        </p>

        {importResult && (
          <div className="mt-4 rounded-lg bg-canvas/70 border border-line p-4 text-sm space-y-1">
            <p className="text-ink">
              新增 <b className="text-income">{importResult.imported}</b> 条 · 跳过重复{" "}
              <b className="text-ink-soft">{importResult.skipped}</b> 条 · 错误{" "}
              <b className="text-expense">{importResult.errors.length}</b> 条
            </p>
            {importResult.errors.length > 0 && (
              <ul className="text-expense text-xs list-disc pl-5 max-h-32 overflow-y-auto">
                {importResult.errors.map((e, i) => (
                  <li key={i}>{e}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      {/* 六期：数据备份 / 恢复 */}
      <section className={sectionCls}>
        <h2 className={h2Cls}>
          <Database size={16} className="text-brand" /> 数据备份与恢复
        </h2>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={doBackup}
            disabled={backingUp}
            className="flex items-center gap-1.5 bg-brand hover:bg-brand-strong disabled:opacity-50 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
          >
            <Archive size={15} /> {backingUp ? "备份中…" : "立即备份"}
          </button>
          <label
            className={`flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium cursor-pointer border transition-colors ${
              restoring
                ? "border-line text-ink-faint"
                : "border-brand/40 text-brand hover:bg-brand-faint"
            }`}
          >
            <Upload size={15} /> {restoring ? "恢复中…" : "从备份文件恢复"}
            <input
              ref={restoreRef}
              type="file"
              accept=".db"
              className="hidden"
              disabled={restoring}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) doRestore(f);
              }}
            />
          </label>
        </div>
        <p className="text-xs text-ink-faint mt-2">
          备份为完整数据库快照（.db 文件），存放在下方备份目录中；恢复前会自动备份当前账本，可随时回退。
        </p>

        {backups.length > 0 && (
          <div className="mt-4 rounded-lg border border-line overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-ink-soft bg-canvas/70 border-b border-line">
                  <th className="px-4 py-2 font-medium">备份文件</th>
                  <th className="px-4 py-2 font-medium">大小</th>
                  <th className="px-4 py-2 font-medium">时间</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/70">
                {backups.slice(0, 8).map((b) => (
                  <tr key={b.name} className="hover:bg-hover/60">
                    <td className="px-4 py-2 text-ink font-mono text-xs">{b.name}</td>
                    <td className="px-4 py-2 text-ink-soft tabular-nums">{fmtSize(b.size)}</td>
                    <td className="px-4 py-2 text-ink-soft tabular-nums">
                      {b.mtime.replace("T", " ").slice(0, 19)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {backups.length > 8 && (
              <p className="px-4 py-2 text-xs text-ink-faint border-t border-line">
                共 {backups.length} 个备份，仅显示最近 8 个。
              </p>
            )}
          </div>
        )}
      </section>

      {/* 九期：同步中心 */}
      <section className={sectionCls}>
        <h2 className={h2Cls}>
          <RefreshCw size={16} className="text-brand" /> 同步中心
        </h2>
        <p className="text-xs text-ink-faint mb-3">
          同步包（Sync Package v1）是桌面与手机之间的手动数据互通格式，按 uuid 自动合并。
        </p>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleSyncExport}
            className="flex items-center gap-1.5 bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
          >
            <Download size={15} /> 导出同步包
          </button>
          <label
            className={`flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium cursor-pointer transition-colors ${
              syncing ? "bg-ink-faint text-white" : "border border-brand/40 text-brand hover:bg-brand-faint"
            }`}
          >
            <Upload size={15} /> {syncing ? "导入中…" : "导入同步包"}
            <input
              ref={syncImportRef}
              type="file"
              accept=".json,application/json"
              className="hidden"
              disabled={syncing}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleSyncImport(f);
              }}
            />
          </label>
        </div>
        {syncResult && (
          <div className="mt-4 rounded-lg bg-canvas/70 border border-line p-4 text-sm space-y-1">
            <p className="text-ink">
              新增 <b className="text-income">{syncResult.imported}</b> 条 · 更新{" "}
              <b className="text-brand">{syncResult.updated}</b> 条 · 跳过{" "}
              <b className="text-ink-soft">{syncResult.skipped}</b> 条
            </p>
          </div>
        )}
      </section>

      {/* 六期：关于 / 检查更新 */}
      <section className={sectionCls}>
        <h2 className={h2Cls}>
          <Info size={16} className="text-brand" /> 关于
        </h2>
        {about && (
          <dl className="text-sm space-y-1.5">
            <div className="flex gap-2">
              <dt className="text-ink-soft w-20 shrink-0">版本</dt>
              <dd className="text-ink font-medium">
                v{about.version}
                {about.desktop && <span className="ml-2 text-xs text-brand bg-brand-soft px-1.5 py-0.5 rounded">桌面版</span>}
              </dd>
            </div>
            <div className="flex gap-2">
              <dt className="text-ink-soft w-20 shrink-0">数据库</dt>
              <dd className="text-ink-soft font-mono text-xs break-all leading-5">{about.db_path}</dd>
            </div>
            <div className="flex gap-2">
              <dt className="text-ink-soft w-20 shrink-0">备份目录</dt>
              <dd className="text-ink-soft font-mono text-xs break-all leading-5">{about.backup_dir}</dd>
            </div>
          </dl>
        )}
        <div className="mt-4">
          <button
            onClick={doCheckUpdate}
            disabled={checkingUpdate}
            className="flex items-center gap-1.5 rounded-lg border border-line px-4 py-2 text-sm text-ink-soft hover:bg-hover disabled:opacity-50 transition-colors"
          >
            <RefreshCw size={14} className={checkingUpdate ? "animate-spin" : ""} />
            {checkingUpdate ? "检查中…" : "检查更新"}
          </button>
          {updateInfo && (
            <div className="mt-3 text-sm rounded-lg border border-line bg-canvas/70 px-4 py-3">
              {!updateInfo.enabled ? (
                <p className="text-ink-faint">
                  未配置更新服务器，当前为离线单机版（如需更新请手动下载替换程序）。
                </p>
              ) : updateInfo.error ? (
                <p className="text-expense">检查失败：{updateInfo.error}</p>
              ) : updateInfo.available ? (
                <p className="text-ink">
                  发现新版本 <b className="text-brand">v{updateInfo.latest}</b>（当前 v{updateInfo.current}）。
                  {updateInfo.url && (
                    <a href={updateInfo.url} target="_blank" rel="noreferrer" className="ml-2 text-brand underline">
                      前往下载
                    </a>
                  )}
                  <span className="block text-xs text-ink-soft mt-1">
                    更新需手动下载并替换程序（自动替换暂不启用，以避免损坏运行中的 EXE）。
                  </span>
                  {updateInfo.notes && <span className="block text-xs text-ink-soft mt-1">{updateInfo.notes}</span>}
                </p>
              ) : (
                <p className="text-income">已是最新版本（v{updateInfo.current}）。</p>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

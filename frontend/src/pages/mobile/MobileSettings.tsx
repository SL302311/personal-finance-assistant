/** 移动端设置（八期 T4 + T7）：JSON 备份导出 / 导入 / 清空本地数据 */
import { useRef } from "react";
import { Download, Upload, Trash2 } from "lucide-react";
import type { FinanceRepository } from "../../repositories/financeRepository";
import { useToast } from "../../components/Toast";
import { localToday } from "../../utils";

interface Props {
  repo: FinanceRepository;
  onChanged: () => void;
}

export default function MobileSettings({ repo, onChanged }: Props) {
  const toast = useToast();
  const fileRef = useRef<HTMLInputElement>(null);

  const exportJson = async () => {
    try {
      const data = await repo.exportData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `finance-sync-${localToday()}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast("已导出备份文件");
    } catch (e) {
      toast(e instanceof Error ? e.message : "导出失败", "error");
    }
  };

  const importJson = async (file: File) => {
    try {
      const text = await file.text();
      const data = JSON.parse(text);
      await repo.importData(data);
      toast("导入成功");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message || "导入失败" : "导入失败", "error");
    }
  };

  const clearLocal = async () => {
    if (!window.confirm("确定清空本地全部数据？此操作不可撤销（仅影响本机移动端）。")) return;
    try {
      await repo.clearAll();
      toast("已清空本地数据");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "清空失败", "error");
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-ink">设置</h1>

      <section className="bg-panel border border-line rounded-xl p-4 space-y-2">
        <h2 className="font-medium text-ink text-sm">同步包（Sync Package v1）</h2>
        <p className="text-xs text-ink-faint">
          包含全部账目数据，格式与桌面同步包一致，支持按 uuid 自动合并去重。
        </p>
        <div className="grid grid-cols-2 gap-2 pt-1">
          <button
            onClick={exportJson}
            className="py-2.5 rounded-lg bg-brand text-white font-medium flex items-center justify-center gap-1.5"
          >
            <Download size={16} /> 导出
          </button>
          <button
            onClick={() => fileRef.current?.click()}
            className="py-2.5 rounded-lg border border-line text-ink-soft font-medium flex items-center justify-center gap-1.5"
          >
            <Upload size={16} /> 导入
          </button>
        </div>
        <input
          ref={fileRef}
          type="file"
          accept="application/json,.json"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) importJson(f);
            e.target.value = "";
          }}
        />
      </section>

      <section className="bg-panel border border-line rounded-xl p-4">
        <button
          onClick={clearLocal}
          className="w-full py-2.5 rounded-lg border border-expense/40 text-expense font-medium flex items-center justify-center gap-1.5"
        >
          <Trash2 size={16} /> 清空本地数据
        </button>
      </section>

      <p className="text-center text-xs text-ink-faint">个人记账助手 · 移动端原型</p>
    </div>
  );
}

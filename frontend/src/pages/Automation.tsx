/** 四期：自动化 —— 常用模板 + 自动分类规则 + 规则预览/应用（六期视觉） */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Bot, Zap } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";
import type {
  Account,
  AutoRule,
  AutoRuleInput,
  Bill,
  BillTemplate,
  BillTemplateInput,
  BillType,
  CategoryInfo,
  RuleMatchMode,
  RuleTarget,
} from "../types";
import { DEFAULT_ICON, RULE_MATCH_MODES } from "../types";
import { fmt } from "../utils";

interface Props {
  categories: CategoryInfo[];
  accounts: Account[];
  dataVersion: number;
  onChanged: () => void;
}

const inputCls =
  "rounded-lg border border-line px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand/35";
const btnCls =
  "bg-brand hover:bg-brand-strong text-white rounded-lg px-4 py-2 text-sm font-medium";

export default function Automation({ categories, accounts, dataVersion, onChanged }: Props) {
  const toast = useToast();
  const [templates, setTemplates] = useState<BillTemplate[]>([]);
  const [rules, setRules] = useState<AutoRule[]>([]);
  const [preview, setPreview] = useState<Array<{ rule_id: number | null; rule_name: string | null; matched: Bill[]; total_matched: number }> | null>(null);

  // 模板表单
  const [tName, setTName] = useState("");
  const [tType, setTType] = useState<BillType>("支出");
  const [tAmount, setTAmount] = useState("");
  const [tCategory, setTCategory] = useState("");
  const [tAccount, setTAccount] = useState("");
  const [tNote, setTNote] = useState("");

  // 规则表单
  const [rName, setRName] = useState("");
  const [rKeyword, setRKeyword] = useState("");
  const [rMatchMode, setRMatchMode] = useState<RuleMatchMode>("contains");
  const [rTarget, setRTarget] = useState<RuleTarget>("both");
  const [rCategory, setRCategory] = useState("");
  const [rAccount, setRAccount] = useState("");
  const [rPriority, setRPriority] = useState("");

  const load = useCallback(async () => {
    try {
      const [t, r] = await Promise.all([api.getTemplates(), api.getAutoRules()]);
      setTemplates(t);
      setRules(r);
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "error");
    }
  }, [toast]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  const availableCats = useMemo(
    () => categories.filter((c) => c.active && (c.type === "通用" || c.type === tType)),
    [categories, tType],
  );
  const ruleCats = useMemo(() => categories.filter((c) => c.active), [categories]);
  const accName = (id: number | null) => {
    if (id == null) return "通用";
    const a = accounts.find((x) => x.id === id);
    return a ? a.name : `#${id}`;
  };
  const iconOf = (n: string) => categories.find((c) => c.name === n)?.icon || DEFAULT_ICON;

  // ---- 模板 ----
  const addTemplate = async () => {
    const v = Number(tAmount);
    if (!tName.trim() || Number.isNaN(v) || v <= 0 || !tCategory) {
      toast("请完整填写模板（名称/金额/分类）", "error");
      return;
    }
    const data: BillTemplateInput = {
      name: tName.trim(),
      type: tType,
      amount: v,
      category: tCategory,
      account_id: tAccount ? Number(tAccount) : null,
      note: tNote.trim(),
    };
    try {
      await api.createTemplate(data);
      toast("模板已保存");
      setTName("");
      setTAmount("");
      setTCategory("");
      setTNote("");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "创建失败", "error");
    }
  };

  const useTemplate = async (t: BillTemplate) => {
    try {
      await api.createBillFromTemplate(t.id, {});
      toast(`已生成「${t.name}」账单`);
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "生成失败", "error");
    }
  };

  const toggleTemplate = async (t: BillTemplate) => {
    try {
      await api.updateTemplate(t.id, { active: !t.active });
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  const removeTemplate = async (t: BillTemplate) => {
    if (!window.confirm(`停用模板「${t.name}」？已生成的账单不受影响。`)) return;
    try {
      await api.deleteTemplate(t.id);
      toast("模板已停用");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  // ---- 规则 ----
  const addRule = async () => {
    if (!rName.trim() || !rKeyword.trim()) {
      toast("请填写规则名称与关键词", "error");
      return;
    }
    if ((rTarget === "category" || rTarget === "both") && !rCategory) {
      toast("该规则需要选择目标分类", "error");
      return;
    }
    if ((rTarget === "account" || rTarget === "both") && !rAccount) {
      toast("该规则需要选择目标账户", "error");
      return;
    }
    const data: AutoRuleInput = {
      name: rName.trim(),
      keyword: rKeyword.trim(),
      match_mode: rMatchMode,
      target: rTarget,
      category: rTarget === "account" ? null : rCategory || null,
      account_id: rTarget === "category" ? null : rAccount ? Number(rAccount) : null,
      priority: Number(rPriority) || 0,
    };
    try {
      await api.createAutoRule(data);
      toast("规则已创建");
      setRName("");
      setRKeyword("");
      setRPriority("");
      setRMatchMode("contains");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "创建失败", "error");
    }
  };

  const previewRules = async () => {
    try {
      const r = await api.previewAutoRules(null, false);
      setPreview(r);
    } catch (e) {
      toast(e instanceof Error ? e.message : "预览失败", "error");
    }
  };

  const applyRules = async () => {
    try {
      const r = await api.applyAutoRules(null);
      toast(r.details[0] || `已更新 ${r.updated} 笔账单`);
      setPreview(null);
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "应用失败", "error");
    }
  };

  const toggleRule = async (r: AutoRule) => {
    try {
      await api.updateAutoRule(r.id, { active: !r.active });
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  const removeRule = async (r: AutoRule) => {
    if (!window.confirm(`停用规则「${r.name}」？已分类的账单不受影响。`)) return;
    try {
      await api.deleteAutoRule(r.id);
      toast("规则已停用");
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "操作失败", "error");
    }
  };

  return (
    <div className="space-y-4">
      {/* 模板 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <h2 className="font-semibold text-ink mb-4 flex items-center gap-1.5">
          <Zap size={16} className="text-gold" /> 常用模板
        </h2>
        <p className="text-xs text-ink-faint mb-3">
          保存高频账单（早餐 / 地铁 / 房租），一键生成，少录重复账。
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {templates.map((t) => (
            <div key={t.id} className={`rounded-lg border p-4 ${t.active ? "border-line" : "border-line bg-canvas/70 opacity-60"}`}>
              <div className="flex items-center justify-between">
                <span className="font-medium text-ink">
                  {iconOf(t.category)} {t.name}
                  {!t.active && <span className="ml-1 text-xs text-ink-faint">（停用）</span>}
                </span>
                <span className={`text-sm font-semibold ${t.type === "收入" ? "text-income" : "text-expense"}`}>
                  {t.type === "收入" ? "+" : "-"}¥ {fmt(t.amount)}
                </span>
              </div>
              <p className="text-xs text-ink-faint mt-1">
                {t.category} · {accName(t.account_id)}
              </p>
              <div className="flex gap-3 mt-3 text-xs">
                <button onClick={() => useTemplate(t)} className="text-brand hover:underline">用此记账</button>
                <button onClick={() => toggleTemplate(t)} className="text-ink-soft hover:underline">{t.active ? "停用" : "启用"}</button>
                <button onClick={() => removeTemplate(t)} className="text-expense/80 hover:underline">删除</button>
              </div>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2 mt-5 pt-4 border-t border-line">
          <input value={tName} onChange={(e) => setTName(e.target.value)} placeholder="模板名（如：早餐）" className={`${inputCls} w-32`} />
          <select value={tType} onChange={(e) => setTType(e.target.value as BillType)} className={inputCls}>
            <option value="支出">支出</option>
            <option value="收入">收入</option>
          </select>
          <input type="number" min="0.01" step="0.01" value={tAmount} onChange={(e) => setTAmount(e.target.value)} placeholder="金额" className={`${inputCls} w-24`} />
          <select value={tCategory} onChange={(e) => setTCategory(e.target.value)} className={inputCls}>
            <option value="">选择分类</option>
            {availableCats.map((c) => (
              <option key={c.id} value={c.name}>{c.icon} {c.name}</option>
            ))}
          </select>
          <select value={tAccount} onChange={(e) => setTAccount(e.target.value)} className={inputCls}>
            <option value="">默认账户</option>
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>{a.name}</option>
            ))}
          </select>
          <input value={tNote} onChange={(e) => setTNote(e.target.value)} placeholder="备注（可选）" className={`${inputCls} w-32`} />
          <button onClick={addTemplate} className={btnCls}>+ 新增模板</button>
        </div>
      </section>

      {/* 自动规则 */}
      <section className="bg-panel rounded-lg border border-line p-6">
        <div className="flex items-center justify-between mb-1">
          <h2 className="font-semibold text-ink flex items-center gap-1.5">
            <Bot size={16} className="text-brand" /> 自动分类规则
          </h2>
          <button onClick={previewRules} className="text-sm text-brand hover:underline">预览命中</button>
        </div>
        <p className="text-xs text-ink-faint mb-3">
          按关键词（备注/分类）自动填分类或账户；高优先级规则先生效。规则只作用于「未对账」账单，应用后可回滚。
        </p>

        {preview && (
          <div className="mb-4 rounded-lg bg-brand-faint border border-brand/25 p-4 text-sm max-h-80 overflow-y-auto">
            <div className="flex items-center justify-between mb-2">
              <span className="font-medium text-brand">规则命中预览</span>
              <button onClick={() => setPreview(null)} className="text-brand/80 hover:underline text-xs">收起</button>
            </div>
            {preview.map((p) => (
              <div key={p.rule_id ?? "all"} className="mb-2">
                <p className="text-brand font-medium">{p.rule_name}：{p.total_matched} 笔将被修改</p>
                {p.matched.slice(0, 5).map((b) => (
                  <p key={b.id} className="text-ink-soft text-xs pl-3">
                    {b.date} · {iconOf(b.category)} {b.category} · ¥{fmt(b.amount)} · {b.note || "—"}
                  </p>
                ))}
              </div>
            ))}
            <button onClick={applyRules} className="mt-1 bg-brand hover:bg-brand-strong text-white rounded-lg px-3 py-1.5 text-xs font-medium">
              应用到未对账账单
            </button>
          </div>
        )}

        <div className="space-y-2">
          {rules.map((r) => (
            <div key={r.id} className={`flex items-center gap-3 rounded-lg border p-3 ${r.active ? "border-line" : "border-line bg-canvas/70 opacity-60"}`}>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-ink truncate">{r.name}</p>
                <p className="text-xs text-ink-faint truncate">
                  {RULE_MATCH_MODES.find((m) => m.value === r.match_mode)?.label ?? "包含"}「{r.keyword}」→{" "}
                  {r.target === "category" && `分类=${r.category}`}
                  {r.target === "account" && `账户=${accName(r.account_id)}`}
                  {r.target === "both" && `分类=${r.category} / 账户=${accName(r.account_id)}`}
                  {" · "}优先级 {r.priority}
                </p>
              </div>
              <button onClick={() => toggleRule(r)} className="text-xs text-brand hover:underline">{r.active ? "暂停" : "启用"}</button>
              <button onClick={() => removeRule(r)} className="text-xs text-expense/80 hover:underline">停用</button>
            </div>
          ))}
          {rules.length === 0 && <p className="text-ink-faint text-sm py-2">还没有自动规则</p>}
        </div>

        <div className="flex flex-wrap items-center gap-2 mt-4 pt-4 border-t border-line">
          <input value={rName} onChange={(e) => setRName(e.target.value)} placeholder="规则名" className={`${inputCls} w-32`} />
          <input value={rKeyword} onChange={(e) => setRKeyword(e.target.value)} placeholder="关键词（逗号分隔多词，如：星巴克,瑞幸）" className={`${inputCls} w-52`} />
          <select value={rMatchMode} onChange={(e) => setRMatchMode(e.target.value as RuleMatchMode)} className={inputCls}>
            {RULE_MATCH_MODES.map((m) => (
              <option key={m.value} value={m.value}>{m.label}</option>
            ))}
          </select>
          <select value={rTarget} onChange={(e) => setRTarget(e.target.value as RuleTarget)} className={inputCls}>
            <option value="both">分类+账户</option>
            <option value="category">仅分类</option>
            <option value="account">仅账户</option>
          </select>
          <select value={rCategory} onChange={(e) => setRCategory(e.target.value)} className={inputCls} disabled={rTarget === "account"}>
            <option value="">目标分类</option>
            {ruleCats.map((c) => (
              <option key={c.id} value={c.name}>{c.icon} {c.name}</option>
            ))}
          </select>
          <select value={rAccount} onChange={(e) => setRAccount(e.target.value)} className={inputCls} disabled={rTarget === "category"}>
            <option value="">目标账户</option>
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>{a.name}</option>
            ))}
          </select>
          <input type="number" min="0" value={rPriority} onChange={(e) => setRPriority(e.target.value)} placeholder="优先级" className={`${inputCls} w-20`} />
          <button onClick={addRule} className={btnCls}>+ 新增规则</button>
        </div>
      </section>
    </div>
  );
}

"""Pydantic 请求 / 响应模型"""
import datetime
import json
from datetime import date as date_type
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BillType = Literal["收入", "支出"]
CategoryType = Literal["收入", "支出", "通用"]
AccountType = Literal["现金", "储蓄卡", "信用卡", "支付宝", "微信", "其他"]
Frequency = Literal["每周", "每月", "每年", "自定义"]
RuleTarget = Literal["category", "account", "both"]
RuleMatchMode = Literal["contains", "equals", "startswith", "endswith", "regex"]


# ---------- 账单 ----------

class BillBase(BaseModel):
    date: date_type
    type: BillType
    amount: float = Field(gt=0, le=99_999_999, description="金额（元），必须大于 0")
    category: str = Field(min_length=1, max_length=20)
    note: str = Field(default="", max_length=200)
    account_id: int | None = Field(default=None, description="归属账户，空则挂默认账户")


class BillCreate(BillBase):
    pass


class BillUpdate(BillBase):
    pass


class BillOut(BillBase):
    id: int
    account_id: int | None
    reviewed: bool = True       # 四期：是否已对账
    source: str = "manual"      # 四期：manual/template/import/recurring
    template_id: int | None = None
    # 九期：通用同步字段
    uuid: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    deleted_at: datetime.datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class BillPage(BaseModel):
    """分页账单列表"""
    items: list[BillOut]
    total: int
    page: int
    page_size: int


class BatchDeleteIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)


class BatchDeleteOut(BaseModel):
    deleted: int


# ---------- 分类 ----------

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    type: CategoryType = "支出"
    icon: str = Field(default="📦", max_length=8)
    sort: int = 0


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=20)
    icon: str | None = Field(default=None, max_length=8)
    sort: int | None = None
    active: bool | None = None


class CategoryOut(CategoryIn):
    id: int
    active: bool
    builtin: bool
    model_config = ConfigDict(from_attributes=True)


# ---------- 预算 ----------

class BudgetIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    category: str | None = Field(default=None, max_length=20, description="空 = 月总预算")
    amount: float = Field(ge=0, le=99_999_999, description="0 表示删除该预算")


class BudgetItem(BaseModel):
    category: str
    icon: str
    budget: float          # 预算额
    spent: float           # 已花
    ratio: float | None    # 使用率 %（budget=0 时为 None）


class BudgetOverview(BaseModel):
    month: str
    total_budget: float | None   # 未设置总预算时为 None
    total_spent: float
    total_ratio: float | None
    items: list[BudgetItem]      # 分类预算明细


# ---------- 统计 / 报表 ----------

class CategoryStat(BaseModel):
    category: str
    amount: float


class MonthlyTrend(BaseModel):
    month: str  # YYYY-MM
    expense: float
    income: float


class AccountBalance(BaseModel):
    """账户及实时余额"""
    id: int
    name: str
    type: str
    opening_balance: float
    sort: int
    active: bool
    balance: float  # 初始余额 + 收入 - 支出 + 转入 - 转出
    statement_day: int | None = None  # 七期：信用卡账单日（1-28）
    payment_day: int | None = None    # 七期：信用卡还款日（1-28）
    # 九期：通用同步字段
    uuid: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    deleted_at: datetime.datetime | None = None


class Statistics(BaseModel):
    today_expense: float
    month_expense: float
    month_income: float
    total_income: float
    total_expense: float
    balance: float                      # 兼容字段：总收入 - 总支出
    total_assets: float                 # 三期：各启用账户余额合计（净资产）
    credit_debt: float                  # 三期：信用卡负债（余额为负的信用卡合计，正数表示欠款）
    accounts: list[AccountBalance]      # 三期：账户分布（仅启用账户）
    credit_cards: list["CreditCardStatus"] = []  # 七期：信用卡还款视图
    monthly_trend: list[MonthlyTrend]
    category_stats: list[CategoryStat]


class DailyExpense(BaseModel):
    day: str      # YYYY-MM-DD
    expense: float


# ---------- 七期：信用卡还款视图 ----------

CreditCardStatusStatus = Literal["unconfigured", "not_due", "due_today", "overdue", "paid"]


class CreditCardStatus(BaseModel):
    """单张信用卡的还款进度视图（八期增强：真实逾期/到期状态）"""
    id: int
    name: str
    debt: float                       # 当前总欠款（正数）
    statement_day: int | None = None  # 账单日（1-28）
    payment_day: int | None = None    # 还款日（1-28）
    due_amount: float                 # 本月应还（账单周期消费）
    paid_amount: float                # 已还（本周期还款入账）
    remaining: float                  # 待还 = 本月应还 - 已还（>=0）
    status: CreditCardStatusStatus = "unconfigured"  # 八期：unconfigured/not_due/due_today/overdue/paid
    due_date: str | None = None       # 八期：真实还款日（ISO yyyy-mm-dd），None=未配置
    overdue_days: int | None = None   # 八期：已逾期天数（>0），None=未逾期/未配置
    days_to_payment: int | None = None  # 距还款日天数（未逾期时有效，逾期/已还时为 None）


class MonthlyReport(BaseModel):
    month: str
    income: float
    expense: float
    balance: float               # 当月结余
    prev_expense: float          # 上月支出
    mom_pct: float | None        # 支出环比 %（上月为 0 时 None）
    daily_avg: float             # 日均消费
    top_category: CategoryStat | None   # 最大支出分类
    large_expenses: list[BillOut]       # 大额支出 TOP5
    daily_trend: list[DailyExpense]     # 每日支出
    category_stats: list[CategoryStat]  # 分类支出


# ---------- 账户（三期） ----------

def _validate_day(v: int | None) -> int | None:
    if v is None:
        return None
    if not (1 <= v <= 28):
        raise ValueError("账单日/还款日必须在 1-28 之间")
    return v


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    type: AccountType = "其他"
    opening_balance: float = Field(default=0, ge=-99_999_999, le=99_999_999)
    sort: int = 0
    statement_day: int | None = Field(default=None, description="信用卡账单日（1-28）")
    payment_day: int | None = Field(default=None, description="信用卡还款日（1-28）")

    @field_validator("statement_day", "payment_day")
    @classmethod
    def _check_day(cls, v):
        return _validate_day(v)


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=20)
    type: AccountType | None = None
    opening_balance: float | None = Field(default=None, ge=-99_999_999, le=99_999_999)
    sort: int | None = None
    active: bool | None = None
    statement_day: int | None = Field(default=None, description="信用卡账单日（1-28）")
    payment_day: int | None = Field(default=None, description="信用卡还款日（1-28）")

    @field_validator("statement_day", "payment_day")
    @classmethod
    def _check_day_update(cls, v):
        return _validate_day(v)


# ---------- 转账（三期） ----------

class TransferIn(BaseModel):
    date: date_type
    from_account_id: int
    to_account_id: int
    amount: float = Field(gt=0, le=99_999_999)
    note: str = Field(default="", max_length=200)


class TransferOut(TransferIn):
    id: int
    # 九期：通用同步字段
    uuid: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    deleted_at: datetime.datetime | None = None
    model_config = ConfigDict(from_attributes=True)


# ---------- 周期账单（三期） ----------

class RecurringIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    type: BillType
    amount: float = Field(gt=0, le=99_999_999)
    category: str = Field(min_length=1, max_length=20)
    account_id: int
    frequency: Frequency
    interval_days: int | None = Field(default=None, ge=1, le=3650, description="仅 frequency=自定义 时必填")
    next_date: date_type


class RecurringUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=30)
    type: BillType | None = None
    amount: float | None = Field(default=None, gt=0, le=99_999_999)
    category: str | None = Field(default=None, min_length=1, max_length=20)
    account_id: int | None = None
    frequency: Frequency | None = None
    interval_days: int | None = Field(default=None, ge=1, le=3650)
    next_date: date_type | None = None
    active: bool | None = None


class RecurringOut(RecurringIn):
    id: int
    active: bool
    last_generated: date_type | None
    # 九期：通用同步字段
    uuid: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    deleted_at: datetime.datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class RunDueResult(BaseModel):
    generated: int                 # 本次生成的账单数
    details: list[str]             # 每条生成说明


# ---------- CSV 导入 ----------

class ImportResult(BaseModel):
    imported: int
    skipped: int          # 重复跳过
    errors: list[str]     # 错误行提示


# ---------- 四期：常用模板 ----------

class BillTemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    type: BillType
    amount: float = Field(gt=0, le=99_999_999)
    category: str = Field(min_length=1, max_length=20)
    account_id: int | None = Field(default=None, description="归属账户，空则挂默认账户")
    note: str = Field(default="", max_length=200)
    sort: int = 0


class BillTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=30)
    type: BillType | None = None
    amount: float | None = Field(default=None, gt=0, le=99_999_999)
    category: str | None = Field(default=None, min_length=1, max_length=20)
    account_id: int | None = None
    note: str | None = Field(default=None, max_length=200)
    sort: int | None = None
    active: bool | None = None


class BillTemplateOut(BillTemplateIn):
    id: int
    active: bool
    # 九期：通用同步字段
    uuid: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    deleted_at: datetime.datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class CreateBillFromTemplateIn(BaseModel):
    """用模板生成账单时的可选覆盖项"""
    date: date_type | None = None
    note: str | None = Field(default=None, max_length=200)
    account_id: int | None = None


# ---------- 四期：自动分类规则 ----------

class AutoRuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    keyword: str = Field(min_length=1, max_length=200, description="逗号分隔多关键词，OR 匹配")
    match_mode: RuleMatchMode = "contains"
    target: RuleTarget = "both"
    category: str | None = Field(default=None, max_length=20)
    account_id: int | None = None
    priority: int = 0


class AutoRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=30)
    keyword: str | None = Field(default=None, min_length=1, max_length=200)
    match_mode: RuleMatchMode | None = None
    target: RuleTarget | None = None
    category: str | None = Field(default=None, max_length=20)
    account_id: int | None = None
    priority: int | None = None
    active: bool | None = None


class AutoRuleOut(AutoRuleIn):
    id: int
    active: bool
    model_config = ConfigDict(from_attributes=True)


class RulePreviewIn(BaseModel):
    """预览某条规则（不传 rule_id 则预览全部活动规则）会命中哪些账单"""
    rule_id: int | None = None
    unreviewed_only: bool = False   # 仅看未对账账单


class RulePreviewOut(BaseModel):
    rule_id: int | None
    rule_name: str | None
    matched: list[BillOut]          # 命中的样例账单（最多 50 条，用于展示）
    total_matched: int               # 实际命中总数（可能远大于样例）


class ApplyResult(BaseModel):
    updated: int                    # 实际被修改的账单数
    details: list[str]


# ---------- 四期：批量编辑 / 复制 ----------

class BatchUpdateIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    category: str | None = None
    account_id: int | None = None   # 显式传 null 表示「不改账户」
    date: date_type | None = None
    note: str | None = Field(default=None, max_length=200)
    reviewed: bool | None = None


class BatchUpdateOut(BaseModel):
    updated: int


class BatchDuplicateIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    reviewed: bool = True           # 复制出的新账单默认已对账
    target_account_id: int | None = None   # 复制到指定账户（空则沿用源账户）
    target_date: date_type | None = None   # 复制到指定日期（空则沿用源日期）


class BatchDuplicateOut(BaseModel):
    created: int


# ---------- 四期：操作日志 / 回滚 ----------

class OperationLogOut(BaseModel):
    id: int
    action: str
    target_type: str
    target_ids: list[int]
    created_at: str
    summary: str                    # 人类可读摘要，如「批量修改 3 笔账单」

    @field_validator("target_ids", mode="before")
    @classmethod
    def _parse_target_ids(cls, v):
        # 数据库存的是 JSON 字符串，反序列化为列表
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, TypeError):
                return []
        return v

    @model_validator(mode="after")
    def _build_summary(self):
        labels = {
            "batch_update": "批量修改账单",
            "apply_auto_rule": "应用自动规则",
            "batch_duplicate": "批量复制账单",
            "bill_create": "新增账单",
            "bill_update": "修改账单",
            "bill_delete": "删除账单",
        }
        base = labels.get(self.action, self.action)
        n = len(self.target_ids)
        self.summary = f"{base}（{n} 笔）"
        return self

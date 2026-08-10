"""数据模型：账单 / 分类 / 预算 / 账户 / 转账 / 周期账单 / 模板 / 规则 / 日志

金额精度方案（二期）：
    数据库统一存整数「分」（Integer），通过 AmountCents TypeDecorator
    在 Python 侧透明转换为 float 元，API 层无感知。

账户体系（三期）：
    Bill.account_id 归属账户；Transfer 独立建模（不计入收支统计）；
    RecurringRule 周期账单规则，run-due 幂等生成（靠 next_date 推进）。

自动化（四期）：
    BillTemplate 常用模板；AutoRule 自动分类规则；OperationLog 操作日志（可回滚）；
    Bill 扩展 reviewed（对账状态）/ source（数据来源）/ template_id（模板来源）。
"""
from datetime import date as date_type, datetime as datetime_type
from uuid import uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

BILL_TYPES = ("收入", "支出")
ACCOUNT_TYPES = ("现金", "储蓄卡", "信用卡", "支付宝", "微信", "其他")
FREQUENCIES = ("每周", "每月", "每年", "自定义")
TEMPLATE_TYPES = ("收入", "支出")
RULE_TARGETS = ("category", "account", "both")  # 自动规则作用：仅分类 / 仅账户 / 两者
RULE_MATCH_MODES = ("contains", "equals", "startswith", "endswith", "regex")  # 关键词匹配方式
DEFAULT_ACCOUNT_NAME = "默认账户"

# 内置分类：(名称, 适用类型, 图标, 排序)。类型 "通用" 表示收入/支出均可用
BUILTIN_CATEGORIES = (
    ("餐饮", "支出", "🍜", 1),
    ("交通", "支出", "🚌", 2),
    ("购物", "支出", "🛍️", 3),
    ("娱乐", "支出", "🎮", 4),
    ("工资", "收入", "💰", 5),
    ("其他", "通用", "📦", 99),
)


class AmountCents(TypeDecorator):
    """金额：DB 存整数分，Python 侧为 float 元"""

    impl = Integer
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else int(round(float(value) * 100))

    def process_result_value(self, value, dialect):
        return None if value is None else value / 100


class Bill(Base):
    """账单记录"""

    __tablename__ = "bills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 九期：通用同步字段
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)
    updated_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now, onupdate=datetime_type.now)
    deleted_at: Mapped[datetime_type | None] = mapped_column(DateTime, nullable=True)
    date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(4), nullable=False)  # 收入 / 支出
    amount: Mapped[float] = mapped_column(AmountCents, nullable=False)  # 元（DB 存分）
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True, index=True
    )  # 三期起必填（迁移期历史数据挂默认账户）
    # 四期：对账 / 来源 / 模板来源
    reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)  # 是否已对账
    source: Mapped[str] = mapped_column(String(12), nullable=False, default="manual")  # manual/template/import/recurring
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("bill_templates.id"), nullable=True, index=True
    )

    __table_args__ = (
        Index("ix_bills_date_type", "date", "type"),
        Index("ix_bills_category", "category"),
    )


class Category(Base):
    """分类配置（支持自定义分类，删除优先做停用）"""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 十期：同步用 uuid
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    type: Mapped[str] = mapped_column(String(4), nullable=False, default="支出")  # 收入/支出/通用
    icon: Mapped[str] = mapped_column(String(8), nullable=False, default="📦")
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Budget(Base):
    """预算：category 为 NULL 表示当月总预算"""

    __tablename__ = "budgets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    amount: Mapped[float] = mapped_column(AmountCents, nullable=False)  # 元（DB 存分）

    __table_args__ = (Index("ix_budgets_month_category", "month", "category", unique=True),)


class Account(Base):
    """账户：现金 / 储蓄卡 / 信用卡 / 支付宝 / 微信 / 其他

    余额 = 初始余额 + 收入 - 支出 + 转入 - 转出（实时计算，不落库）
    """

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 九期：通用同步字段
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)
    updated_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now, onupdate=datetime_type.now)
    deleted_at: Mapped[datetime_type | None] = mapped_column(DateTime, nullable=True)
    name: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    type: Mapped[str] = mapped_column(String(8), nullable=False, default="其他")
    opening_balance: Mapped[float] = mapped_column(AmountCents, nullable=False, default=0)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # 七期：信用卡账单日 / 还款日（1-28，可空；非信用卡留空）
    statement_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payment_day: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Transfer(Base):
    """账户间转账：只影响两侧账户余额，不进入收入/支出统计"""

    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 九期：通用同步字段
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)
    updated_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now, onupdate=datetime_type.now)
    deleted_at: Mapped[datetime_type | None] = mapped_column(DateTime, nullable=True)
    date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    from_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    to_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(AmountCents, nullable=False)  # 元（DB 存分）
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="")


class RecurringRule(Base):
    """周期账单规则：工资 / 房租 / 订阅等

    幂等性：run-due 生成账单后将 next_date 推进到未来，
    同一天重复运行不会重复入账；last_generated 仅作审计。
    """

    __tablename__ = "recurring_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 九期：通用同步字段
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)
    updated_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now, onupdate=datetime_type.now)
    deleted_at: Mapped[datetime_type | None] = mapped_column(DateTime, nullable=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)  # 如「房租」「工资」
    type: Mapped[str] = mapped_column(String(4), nullable=False)   # 收入 / 支出
    amount: Mapped[float] = mapped_column(AmountCents, nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    frequency: Mapped[str] = mapped_column(String(8), nullable=False)  # 每周/每月/每年/自定义
    interval_days: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 自定义间隔天数
    next_date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_generated: Mapped[date_type | None] = mapped_column(Date, nullable=True)


# ---------- 四期：常用模板 ----------

class BillTemplate(Base):
    """常用账单模板：早餐 / 地铁 / 房租等高频账单一键生成"""

    __tablename__ = "bill_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 九期：通用同步字段
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)
    updated_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now, onupdate=datetime_type.now)
    deleted_at: Mapped[datetime_type | None] = mapped_column(DateTime, nullable=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    type: Mapped[str] = mapped_column(String(4), nullable=False)  # 收入 / 支出
    amount: Mapped[float] = mapped_column(AmountCents, nullable=False)  # 元（DB 存分）
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True, index=True
    )  # 空 → 默认账户
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


# ---------- 四期：自动分类规则 ----------

class AutoRule(Base):
    """自动分类规则：按关键词匹配账单的备注/分类，自动填分类与账户

    四期增强：keyword 支持逗号分隔多关键词（OR 匹配）；
    match_mode 支持 contains/equals/startswith/endswith/regex。
    """

    __tablename__ = "auto_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    keyword: Mapped[str] = mapped_column(String(200), nullable=False)  # 逗号分隔多关键词（OR 匹配）
    match_mode: Mapped[str] = mapped_column(String(12), nullable=False, default="contains")  # 匹配方式
    target: Mapped[str] = mapped_column(String(8), nullable=False, default="both")  # category/account/both
    category: Mapped[str | None] = mapped_column(String(20), nullable=True)  # target 含 category 时必填
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True
    )  # target 含 account 时必填
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 数值大者优先
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


# ---------- 四期：操作日志（批量 / 自动化，可回滚） ----------

class OperationLog(Base):
    """批量编辑 / 规则应用的审计日志，before/after 存 JSON，可一键回滚"""

    __tablename__ = "operation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(24), nullable=False)  # batch_update / apply_auto_rule / batch_duplicate
    target_type: Mapped[str] = mapped_column(String(12), nullable=False, default="bill")
    target_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON 列表
    before_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")  # JSON: {id: {field: old}}
    after_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")  # JSON: {id: {field: new}} / {created_ids: [...]}
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)


# ---------- 九期：净资产快照 ----------

class NetWorthSnapshot(Base):
    """每日净资产快照：资产、负债、净资产、信用卡待还"""

    __tablename__ = "net_worth_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date_type] = mapped_column(Date, nullable=False, unique=True, index=True)
    total_assets: Mapped[float] = mapped_column(AmountCents, nullable=False)
    credit_debt: Mapped[float] = mapped_column(AmountCents, nullable=False, default=0)
    net_worth: Mapped[float] = mapped_column(AmountCents, nullable=False)
    month_income: Mapped[float] = mapped_column(AmountCents, nullable=False, default=0)
    month_expense: Mapped[float] = mapped_column(AmountCents, nullable=False, default=0)
    created_at: Mapped[datetime_type] = mapped_column(DateTime, nullable=False, default=datetime_type.now)

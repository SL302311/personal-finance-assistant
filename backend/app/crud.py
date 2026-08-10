"""数据库操作封装

注意：Bill.amount 经 AmountCents 存储为整数分。
SQLAlchemy 的 func.sum(Bill.amount) 会继承 AmountCents 类型，
结果已自动转回「元」，这里只需做二位小数舍入（_c2y）。
"""
import calendar
import re
from datetime import date, timedelta

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from . import models, schemas


def _c2y(value) -> float:
    """聚合结果舍入为二位小数（sum 已由 AmountCents 自动转元）"""
    return round(float(value or 0), 2)


def _today() -> date:
    return date.today()


def _prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def _clamp_day(year: int, month: int, day: int) -> int:
    """把账单日/还款日收敛到该月实际存在的日期（如 2 月没有 30 日）"""
    return min(day, calendar.monthrange(year, month)[1])


def _statement_date_for_month(year: int, month: int, sd: int) -> date:
    return date(year, month, _clamp_day(year, month, sd))


def _credit_statement_dates(today: date, sd: int) -> tuple[date, date]:
    """返回 (上一账单日, 当前账单日]，窗口为开区间左、闭区间右。

    当前账单日 = 最近一个 ≤ today 的账单日（与本月或上月相关）。
    """
    this_month_sd = _statement_date_for_month(today.year, today.month, sd)
    if today >= this_month_sd:
        this_statement = this_month_sd
        y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    else:
        y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        this_statement = _statement_date_for_month(y, m, sd)
    py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
    prev_statement = _statement_date_for_month(py, pm, sd)
    return prev_statement, this_statement


def _next_payment_date(today: date, pd: int) -> date | None:
    """最近一个 ≥ today 的还款日（跨本/下月查找）"""
    if not pd:
        return None
    for offset in (0, 1, 2):
        y, m = today.year, today.month + offset
        while m > 12:
            y += 1
            m -= 12
        cand = date(y, m, _clamp_day(y, m, pd))
        if cand >= today:
            return cand
    return None


def _payment_due_date(statement: date, pd: int) -> date | None:
    """还款日锚定到账单周期：若 pd >= 账单日则同月 pd 日，否则下月 pd 日。
    八期：逾期不再跳到下个未来还款日（如账单日 5 号、还款日 25 号 → 当月 25 号）。"""
    if not pd:
        return None
    if pd >= statement.day:
        y, m = statement.year, statement.month
    else:
        y, m = statement.year, statement.month
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return date(y, m, _clamp_day(y, m, pd))


_month_col = func.strftime("%Y-%m", models.Bill.date)


# ---------- 账单 ----------

def query_bills(
    db: Session,
    *,
    start: date | None = None,
    end: date | None = None,
    type: str | None = None,
    category: str | None = None,
    keyword: str | None = None,
    account_id: int | None = None,
    reviewed: bool | None = None,  # 四期：对账状态筛选（None=全部）
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[models.Bill], int]:
    """筛选 + 搜索 + 分页，返回 (items, total)"""
    q = db.query(models.Bill)
    q = q.filter(models.Bill.deleted_at.is_(None))  # 十期：默认过滤软删除
    if start:
        q = q.filter(models.Bill.date >= start)
    if end:
        q = q.filter(models.Bill.date <= end)
    if type:
        q = q.filter(models.Bill.type == type)
    if category:
        q = q.filter(models.Bill.category == category)
    if account_id:
        q = q.filter(models.Bill.account_id == account_id)
    if reviewed is not None:
        q = q.filter(models.Bill.reviewed.is_(reviewed))
    if keyword:
        like = f"%{keyword}%"
        q = q.filter(or_(models.Bill.note.like(like), models.Bill.category.like(like)))
    total = q.count()
    items = (
        q.order_by(models.Bill.date.desc(), models.Bill.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def get_bill(db: Session, bill_id: int) -> models.Bill | None:
    return db.get(models.Bill, bill_id)


def fallback_account_id(db: Session) -> int:
    """默认账户永不会被停用（见 delete_account），此处优先返回默认账户；
    若默认账户意外失效，回落到第一个启用账户，保证账单必有归属。"""
    default = (
        db.query(models.Account)
        .filter(models.Account.name == models.DEFAULT_ACCOUNT_NAME)
        .first()
    )
    if default is not None and default.active:
        return default.id
    first = db.query(models.Account).filter(models.Account.active.is_(True)).order_by(
        models.Account.sort, models.Account.id
    ).first()
    return (first or default).id


def _bill_snapshot(b: models.Bill) -> dict:
    """账单完整快照，便于删除后回滚重建（日期转 iso 字符串以 JSON 化）"""
    return {
        "date": b.date.isoformat() if b.date else None,
        "type": b.type,
        "amount": b.amount,
        "category": b.category,
        "note": b.note,
        "account_id": b.account_id,
        "reviewed": b.reviewed,
        "source": b.source,
        "template_id": b.template_id,
    }


def _snapshot_fields(obj: models.Bill, fields: list[str]) -> dict:
    out: dict = {}
    for k in fields:
        v = getattr(obj, k)
        out[k] = v.isoformat() if isinstance(v, date) else v
    return out


def create_bill(db: Session, bill: schemas.BillCreate) -> models.Bill:
    data = bill.model_dump()
    if data.get("account_id") is None:
        data["account_id"] = fallback_account_id(db)
    obj = models.Bill(**data)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    _add_log(
        db,
        action="bill_create",
        target_type="bill",
        target_ids=[obj.id],
        before_json={},
        after_json={"created_ids": [obj.id], "snapshot": _bill_snapshot(obj)},
    )
    return obj


def update_bill(db: Session, bill_id: int, bill: schemas.BillUpdate) -> models.Bill | None:
    obj = db.get(models.Bill, bill_id)
    if obj is None:
        return None
    data = bill.model_dump()
    if data.get("account_id") is None:
        data["account_id"] = obj.account_id or fallback_account_id(db)
    before = _snapshot_fields(obj, list(data.keys()))
    for k, v in data.items():
        setattr(obj, k, v)
    after = _snapshot_fields(obj, list(data.keys()))
    db.commit()
    db.refresh(obj)
    _add_log(
        db,
        action="bill_update",
        target_type="bill",
        target_ids=[obj.id],
        before_json={str(obj.id): before},
        after_json={str(obj.id): after},
    )
    return obj


def delete_bill(db: Session, bill_id: int) -> bool:
    obj = db.get(models.Bill, bill_id)
    if obj is None:
        return False
    snap = _bill_snapshot(obj)
    db.delete(obj)
    db.commit()
    _add_log(
        db,
        action="bill_delete",
        target_type="bill",
        target_ids=[bill_id],
        before_json={str(bill_id): snap},
        after_json={},
    )
    return True


def batch_delete_bills(db: Session, ids: list[int]) -> int:
    n = (
        db.query(models.Bill)
        .filter(models.Bill.id.in_(ids))
        .delete(synchronize_session=False)
    )
    db.commit()
    return n


# ---------- 分类 ----------

def ensure_builtin_categories(db: Session) -> None:
    """确保内置分类存在（幂等，启动时调用）"""
    existing = {c.name for c in db.query(models.Category).all()}
    added = False
    for name, type_, icon, sort in models.BUILTIN_CATEGORIES:
        if name not in existing:
            db.add(models.Category(name=name, type=type_, icon=icon, sort=sort, builtin=True))
            added = True
    if added:
        db.commit()


def list_categories(db: Session, include_inactive: bool = False) -> list[models.Category]:
    q = db.query(models.Category)
    if not include_inactive:
        q = q.filter(models.Category.active.is_(True))
    return q.order_by(models.Category.sort, models.Category.id).all()


def get_category_by_name(db: Session, name: str) -> models.Category | None:
    return db.query(models.Category).filter(models.Category.name == name).first()


def create_category(db: Session, data: schemas.CategoryIn) -> models.Category | None:
    """重名返回 None"""
    if get_category_by_name(db, data.name):
        return None
    obj = models.Category(**data.model_dump(), builtin=False)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_category(db: Session, cat_id: int, data: schemas.CategoryUpdate) -> models.Category | None:
    obj = db.get(models.Category, cat_id)
    if obj is None:
        return None
    payload = data.model_dump(exclude_none=True)
    new_name = payload.get("name")
    if new_name and new_name != obj.name:
        if get_category_by_name(db, new_name):
            raise ValueError("分类名称已存在")
        # 同步更新历史账单引用，保持数据一致
        db.query(models.Bill).filter(models.Bill.category == obj.name).update(
            {models.Bill.category: new_name}, synchronize_session=False
        )
    for k, v in payload.items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


def delete_category(db: Session, cat_id: int) -> str | None:
    """内置或被历史账单引用 → 停用；否则硬删除。返回 'deactivated' / 'deleted' / None"""
    obj = db.get(models.Category, cat_id)
    if obj is None:
        return None
    referenced = (
        db.query(models.Bill.id).filter(models.Bill.category == obj.name).first() is not None
    )
    if obj.builtin or referenced:
        obj.active = False
        db.commit()
        return "deactivated"
    db.delete(obj)
    db.commit()
    return "deleted"


# ---------- 预算 ----------

def upsert_budget(db: Session, data: schemas.BudgetIn) -> None:
    """amount=0 表示删除该条预算"""
    q = db.query(models.Budget).filter(models.Budget.month == data.month)
    q = (
        q.filter(models.Budget.category.is_(None))
        if data.category is None
        else q.filter(models.Budget.category == data.category)
    )
    obj = q.first()
    if data.amount <= 0:
        if obj:
            db.delete(obj)
            db.commit()
        return
    if obj:
        obj.amount = data.amount
    else:
        db.add(models.Budget(month=data.month, category=data.category, amount=data.amount))
    db.commit()


def get_budget_overview(db: Session, month: str) -> schemas.BudgetOverview:
    budgets = db.query(models.Budget).filter(models.Budget.month == month).all()
    total_budget = next((b.amount for b in budgets if b.category is None), None)

    # 当月各分类支出（分）
    spent_rows = (
        db.query(models.Bill.category, func.sum(models.Bill.amount))
        .filter(models.Bill.type == "支出", _month_col == month)
        .group_by(models.Bill.category)
        .all()
    )
    spent_map = {c: _c2y(v) for c, v in spent_rows}
    total_spent = round(sum(spent_map.values()), 2)

    icons = {c.name: c.icon for c in db.query(models.Category).all()}
    items = []
    for b in budgets:
        if b.category is None:
            continue
        spent = spent_map.get(b.category, 0.0)
        items.append(
            schemas.BudgetItem(
                category=b.category,
                icon=icons.get(b.category, "📦"),
                budget=b.amount,
                spent=spent,
                ratio=round(spent / b.amount * 100, 1) if b.amount > 0 else None,
            )
        )
    items.sort(key=lambda x: -(x.ratio or 0))
    return schemas.BudgetOverview(
        month=month,
        total_budget=total_budget,
        total_spent=total_spent,
        total_ratio=round(total_spent / total_budget * 100, 1) if total_budget else None,
        items=items,
    )


# ---------- 统计（Dashboard） ----------

def _sum(db: Session, **filters) -> float:
    q = db.query(func.coalesce(func.sum(models.Bill.amount), 0))
    q = q.filter(models.Bill.deleted_at.is_(None))  # 十期：不统计软删账单
    if "type" in filters:
        q = q.filter(models.Bill.type == filters["type"])
    if "date" in filters:
        q = q.filter(models.Bill.date == filters["date"])
    if "month" in filters:
        q = q.filter(_month_col == filters["month"])
    return _c2y(q.scalar())


def get_statistics(db: Session) -> schemas.Statistics:
    today = date.today()
    this_month = today.strftime("%Y-%m")

    total_income = _sum(db, type="收入")
    total_expense = _sum(db, type="支出")

    months: list[str] = []
    y, m = today.year, today.month
    for _ in range(6):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()

    rows = (
        db.query(_month_col.label("month"), models.Bill.type, func.sum(models.Bill.amount))
        .filter(_month_col.in_(months))
        .group_by("month", models.Bill.type)
        .all()
    )
    trend_map: dict[str, dict[str, float]] = {mo: {"收入": 0.0, "支出": 0.0} for mo in months}
    for mo, t, amt in rows:
        trend_map[mo][t] = _c2y(amt)

    cat_rows = (
        db.query(models.Bill.category, func.sum(models.Bill.amount))
        .filter(models.Bill.type == "支出", _month_col == this_month)
        .group_by(models.Bill.category)
        .order_by(func.sum(models.Bill.amount).desc())
        .all()
    )

    # 三期：账户余额 / 净资产 / 信用卡负债
    accounts = list_accounts_with_balance(db, include_inactive=False)
    total_assets = round(sum(a.balance for a in accounts), 2)
    credit_debt = round(
        sum(-a.balance for a in accounts if a.type == "信用卡" and a.balance < 0), 2
    )

    # 七期：信用卡还款视图
    credit_cards = [
        _credit_card_status(db, a, today) for a in accounts if a.type == "信用卡"
    ]

    return schemas.Statistics(
        today_expense=_sum(db, type="支出", date=today),
        month_expense=_sum(db, type="支出", month=this_month),
        month_income=_sum(db, type="收入", month=this_month),
        total_income=total_income,
        total_expense=total_expense,
        balance=round(total_income - total_expense, 2),
        total_assets=total_assets,
        credit_debt=credit_debt,
        accounts=accounts,
        credit_cards=credit_cards,
        monthly_trend=[
            schemas.MonthlyTrend(month=mo, expense=trend_map[mo]["支出"], income=trend_map[mo]["收入"])
            for mo in months
        ],
        category_stats=[schemas.CategoryStat(category=c, amount=_c2y(a)) for c, a in cat_rows],
    )


def _credit_card_status(db: Session, acc: schemas.AccountBalance, today: date) -> schemas.CreditCardStatus:
    """计算单张信用卡的还款进度（七期 + 八期增强）。

    - 有账单日：本月应还 = 上一账单日< 消费 ≤ 当前账单日；已还 = 当前账单日< 还款入账 ≤ 今日。
    - 无账单日：本月应还回退为当前总欠款，已还为 0。
    - 八期：due_date 锚定到账单周期（账单月之后一个月的还款日），逾期时 status=overdue 并给出
      overdue_days，不再跳到下个未来还款日。
    """
    debt = round(max(0.0, -acc.balance), 2)
    sd, pd = acc.statement_day, acc.payment_day
    if sd:
        prev_stmt, this_stmt = _credit_statement_dates(today, sd)
        due = _c2y(
            db.query(func.coalesce(func.sum(models.Bill.amount), 0))
            .filter(
                models.Bill.account_id == acc.id,
                models.Bill.type == "支出",
                models.Bill.date > prev_stmt,
                models.Bill.date <= this_stmt,
            )
            .scalar()
        )
        paid = _c2y(
            db.query(func.coalesce(func.sum(models.Transfer.amount), 0))
            .filter(
                models.Transfer.to_account_id == acc.id,
                models.Transfer.date > this_stmt,
                models.Transfer.date <= today,
            )
            .scalar()
        )
        due_amount = round(due, 2)
        paid_amount = round(paid, 2)
    else:
        due_amount = debt
        paid_amount = 0.0
    remaining = round(max(0.0, due_amount - paid_amount), 2)

    # 计算真实还款日：有账单日→账单月之后一个月；无账单日但有还款日→下一个未来还款日
    due: date | None = None
    if pd and sd:
        due = _payment_due_date(this_stmt, pd)
    elif pd and not sd:
        due = _next_payment_date(today, pd)

    status: schemas.CreditCardStatusStatus = "unconfigured"
    due_date = due.isoformat() if due else None
    overdue_days: int | None = None
    days_to_payment: int | None = None
    if due is not None:
        if remaining <= 0:
            status = "paid"
        elif due > today:
            status = "not_due"
            days_to_payment = (due - today).days
        elif due == today:
            status = "due_today"
            days_to_payment = 0
        else:
            status = "overdue"
            overdue_days = (today - due).days

    return schemas.CreditCardStatus(
        id=acc.id, name=acc.name, debt=debt,
        statement_day=sd, payment_day=pd,
        due_amount=due_amount, paid_amount=paid_amount,
        remaining=remaining, status=status,
        due_date=due_date, overdue_days=overdue_days,
        days_to_payment=days_to_payment,
    )


# ---------- 月度报表 ----------

def get_monthly_report(db: Session, month: str) -> schemas.MonthlyReport:
    income = _sum(db, type="收入", month=month)
    expense = _sum(db, type="支出", month=month)
    prev = _prev_month(month)
    prev_expense = _sum(db, type="支出", month=prev)

    today = date.today()
    y, m = int(month[:4]), int(month[5:7])
    days_in_month = calendar.monthrange(y, m)[1]
    if month == today.strftime("%Y-%m"):
        days = max(today.day, 1)          # 当月：按已过天数
    else:
        days = days_in_month              # 历史月：按整月

    # 分类支出
    cat_rows = (
        db.query(models.Bill.category, func.sum(models.Bill.amount))
        .filter(models.Bill.type == "支出", _month_col == month)
        .group_by(models.Bill.category)
        .order_by(func.sum(models.Bill.amount).desc())
        .all()
    )
    category_stats = [schemas.CategoryStat(category=c, amount=_c2y(a)) for c, a in cat_rows]

    # 大额支出 TOP5
    large = (
        db.query(models.Bill)
        .filter(models.Bill.type == "支出", _month_col == month)
        .order_by(models.Bill.amount.desc())
        .limit(5)
        .all()
    )

    # 每日支出（补全整月日期）
    day_col = func.strftime("%Y-%m-%d", models.Bill.date)
    day_rows = (
        db.query(day_col.label("d"), func.sum(models.Bill.amount))
        .filter(models.Bill.type == "支出", _month_col == month)
        .group_by("d")
        .all()
    )
    day_map = {d: _c2y(v) for d, v in day_rows}
    first = date(y, m, 1)
    daily_trend = [
        schemas.DailyExpense(
            day=(first + timedelta(days=i)).isoformat(),
            expense=day_map.get((first + timedelta(days=i)).isoformat(), 0.0),
        )
        for i in range(days_in_month)
    ]

    return schemas.MonthlyReport(
        month=month,
        income=income,
        expense=expense,
        balance=round(income - expense, 2),
        prev_expense=prev_expense,
        mom_pct=round((expense - prev_expense) / prev_expense * 100, 1) if prev_expense > 0 else None,
        daily_avg=round(expense / days, 2),
        top_category=category_stats[0] if category_stats else None,
        large_expenses=large,
        daily_trend=daily_trend,
        category_stats=category_stats,
    )


# ---------- 账户（三期） ----------

def ensure_default_account(db: Session) -> models.Account:
    """确保默认账户存在（幂等）"""
    obj = (
        db.query(models.Account)
        .filter(models.Account.name == models.DEFAULT_ACCOUNT_NAME)
        .first()
    )
    if obj is None:
        obj = models.Account(
            name=models.DEFAULT_ACCOUNT_NAME, type="现金", opening_balance=0, sort=0
        )
        db.add(obj)
        db.commit()
        db.refresh(obj)
    return obj


def get_account(db: Session, account_id: int) -> models.Account | None:
    return db.get(models.Account, account_id)


def account_balance(db: Session, account: models.Account) -> float:
    """余额 = 初始余额 + 收入 - 支出 + 转入 - 转出"""
    income = _c2y(
        db.query(func.coalesce(func.sum(models.Bill.amount), 0))
        .filter(models.Bill.account_id == account.id, models.Bill.type == "收入")
        .scalar()
    )
    expense = _c2y(
        db.query(func.coalesce(func.sum(models.Bill.amount), 0))
        .filter(models.Bill.account_id == account.id, models.Bill.type == "支出")
        .scalar()
    )
    t_in = _c2y(
        db.query(func.coalesce(func.sum(models.Transfer.amount), 0))
        .filter(models.Transfer.to_account_id == account.id)
        .scalar()
    )
    t_out = _c2y(
        db.query(func.coalesce(func.sum(models.Transfer.amount), 0))
        .filter(models.Transfer.from_account_id == account.id)
        .scalar()
    )
    return round(account.opening_balance + income - expense + t_in - t_out, 2)


def list_accounts_with_balance(
    db: Session, include_inactive: bool = False
) -> list[schemas.AccountBalance]:
    q = db.query(models.Account)
    q = q.filter(models.Account.deleted_at.is_(None))  # 十期：默认过滤软删除
    if not include_inactive:
        q = q.filter(models.Account.active.is_(True))
    accounts = q.order_by(models.Account.sort, models.Account.id).all()
    return [
        schemas.AccountBalance(
            id=a.id, name=a.name, type=a.type, opening_balance=a.opening_balance,
            sort=a.sort, active=a.active, balance=account_balance(db, a),
            statement_day=a.statement_day, payment_day=a.payment_day,
        )
        for a in accounts
    ]


def create_account(db: Session, data: schemas.AccountIn) -> models.Account | None:
    """重名返回 None；非信用卡账户自动清空账单日/还款日"""
    if db.query(models.Account).filter(models.Account.name == data.name).first():
        return None
    dump = data.model_dump()
    if data.type != "信用卡":
        dump["statement_day"] = None
        dump["payment_day"] = None
    obj = models.Account(**dump)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_account(db: Session, account_id: int, data: schemas.AccountUpdate) -> models.Account | None:
    obj = db.get(models.Account, account_id)
    if obj is None:
        return None
    if obj.name == models.DEFAULT_ACCOUNT_NAME and data.active is False:
        raise ValueError("默认账户不可停用")
    # 八期：exclude_unset 才能区分「显式清空」与「未传」，支持账单日/还款日置空
    payload = data.model_dump(exclude_unset=True)
    # 非信用卡账户：强制清空账单日/还款日（即便请求未提及）
    final_type = payload.get("type", obj.type)
    if final_type != "信用卡":
        payload["statement_day"] = None
        payload["payment_day"] = None
    new_name = payload.get("name")
    if new_name and new_name != obj.name:
        if db.query(models.Account).filter(models.Account.name == new_name).first():
            raise ValueError("账户名称已存在")
    for k, v in payload.items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


def delete_account(db: Session, account_id: int) -> str | None:
    """被账单/转账/周期规则引用 → 停用；否则硬删除。返回 'deactivated' / 'deleted' / 'protected' / None
    protected：默认账户不可删除（也不允许停用）。"""
    obj = db.get(models.Account, account_id)
    if obj is None:
        return None
    if obj.name == models.DEFAULT_ACCOUNT_NAME:
        return "protected"
    referenced = (
        db.query(models.Bill.id).filter(models.Bill.account_id == account_id).first() is not None
        or db.query(models.Transfer.id).filter(
            or_(
                models.Transfer.from_account_id == account_id,
                models.Transfer.to_account_id == account_id,
            )
        ).first() is not None
        or db.query(models.RecurringRule.id).filter(
            models.RecurringRule.account_id == account_id
        ).first() is not None
    )
    if referenced:
        obj.active = False
        db.commit()
        return "deactivated"
    db.delete(obj)
    db.commit()
    return "deleted"


# ---------- 转账（三期） ----------

def create_transfer(db: Session, data: schemas.TransferIn) -> models.Transfer:
    obj = models.Transfer(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def query_transfers(
    db: Session,
    *,
    start: date | None = None,
    end: date | None = None,
    account_id: int | None = None,
) -> list[models.Transfer]:
    q = db.query(models.Transfer)
    if start:
        q = q.filter(models.Transfer.date >= start)
    if end:
        q = q.filter(models.Transfer.date <= end)
    if account_id:
        q = q.filter(
            or_(
                models.Transfer.from_account_id == account_id,
                models.Transfer.to_account_id == account_id,
            )
        )
    return q.order_by(models.Transfer.date.desc(), models.Transfer.id.desc()).all()


def delete_transfer(db: Session, transfer_id: int) -> bool:
    obj = db.get(models.Transfer, transfer_id)
    if obj is None:
        return False
    db.delete(obj)
    db.commit()
    return True


# ---------- 周期账单（三期） ----------

def _advance(d: date, frequency: str, interval_days: int | None) -> date:
    """按频率推进下一次日期（月末/闰年自动收敛）"""
    if frequency == "每周":
        return d + timedelta(days=7)
    if frequency == "自定义":
        return d + timedelta(days=interval_days or 30)
    if frequency == "每月":
        y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
        return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))
    # 每年
    y = d.year + 1
    return date(y, d.month, min(d.day, calendar.monthrange(y, d.month)[1]))


def list_recurring(db: Session, include_inactive: bool = True) -> list[models.RecurringRule]:
    q = db.query(models.RecurringRule)
    q = q.filter(models.RecurringRule.deleted_at.is_(None))  # 十期：默认过滤软删除
    if not include_inactive:
        q = q.filter(models.RecurringRule.active.is_(True))
    return q.order_by(models.RecurringRule.next_date, models.RecurringRule.id).all()


def create_recurring(db: Session, data: schemas.RecurringIn) -> models.RecurringRule:
    obj = models.RecurringRule(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_recurring(
    db: Session, rule_id: int, data: schemas.RecurringUpdate
) -> models.RecurringRule | None:
    obj = db.get(models.RecurringRule, rule_id)
    if obj is None:
        return None
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


def deactivate_recurring(db: Session, rule_id: int) -> bool:
    obj = db.get(models.RecurringRule, rule_id)
    if obj is None:
        return False
    obj.active = False
    db.commit()
    return True


def run_due_recurring(db: Session, today: date | None = None) -> schemas.RunDueResult:
    """生成所有到期的周期账单。

    幂等：每生成一笔就把 next_date 推进；next_date > today 后停止。
    同一天重复调用不会重复入账。
    """
    today = today or date.today()
    generated = 0
    details: list[str] = []
    rules = (
        db.query(models.RecurringRule)
        .filter(models.RecurringRule.active.is_(True), models.RecurringRule.next_date <= today)
        .all()
    )
    for rule in rules:
        guard = 0
        while rule.next_date <= today and guard < 400:
            db.add(
                models.Bill(
                    date=rule.next_date,
                    type=rule.type,
                    amount=rule.amount,
                    category=rule.category,
                    note=f"[周期] {rule.name}",
                    account_id=rule.account_id,
                    source="recurring",
                )
            )
            details.append(f"{rule.name}：{rule.next_date.isoformat()} {rule.type} ¥{rule.amount:.2f}")
            rule.next_date = _advance(rule.next_date, rule.frequency, rule.interval_days)
            rule.last_generated = today
            generated += 1
            guard += 1
    db.commit()
    return schemas.RunDueResult(generated=generated, details=details)


# ---------- 四期：常用模板 ----------

def list_templates(
    db: Session, include_inactive: bool = False, account_id: int | None = None
) -> list[models.BillTemplate]:
    """account_id 给定时，返回「通用模板（account_id 为空）」+「该账户专属模板」"""
    q = db.query(models.BillTemplate)
    q = q.filter(models.BillTemplate.deleted_at.is_(None))  # 十期：默认过滤软删除
    if account_id is not None:
        q = q.filter(
            or_(
                models.BillTemplate.account_id == account_id,
                models.BillTemplate.account_id.is_(None),
            )
        )
    if not include_inactive:
        q = q.filter(models.BillTemplate.active.is_(True))
    return q.order_by(models.BillTemplate.sort, models.BillTemplate.id).all()


def get_template(db: Session, template_id: int) -> models.BillTemplate | None:
    return db.get(models.BillTemplate, template_id)


def create_template(db: Session, data: schemas.BillTemplateIn) -> models.BillTemplate:
    payload = data.model_dump()
    # 模板 account_id 为 None 表示「通用模板」（对所有账户可用），不要回落默认账户
    obj = models.BillTemplate(**payload)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_template(
    db: Session, template_id: int, data: schemas.BillTemplateUpdate
) -> models.BillTemplate | None:
    obj = db.get(models.BillTemplate, template_id)
    if obj is None:
        return None
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


def delete_template(db: Session, template_id: int) -> bool:
    """模板只停用不硬删（避免影响历史引用）"""
    obj = db.get(models.BillTemplate, template_id)
    if obj is None:
        return False
    obj.active = False
    db.commit()
    return True


def create_bill_from_template(
    db: Session,
    template_id: int,
    *,
    date: date | None = None,
    note: str | None = None,
    account_id: int | None = None,
) -> models.Bill | None:
    """用模板一键生成账单，记录 template_id 与 source=template"""
    t = db.get(models.BillTemplate, template_id)
    if t is None or not t.active:
        return None
    aid = account_id if account_id is not None else (t.account_id or fallback_account_id(db))
    obj = models.Bill(
        date=date or _today(),
        type=t.type,
        amount=t.amount,
        category=t.category,
        note=(note if note is not None else t.note),
        account_id=aid,
        reviewed=True,
        source="template",
        template_id=t.id,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


# ---------- 四期：自动分类规则 ----------

def list_auto_rules(db: Session, include_inactive: bool = False) -> list[models.AutoRule]:
    q = db.query(models.AutoRule)
    if not include_inactive:
        q = q.filter(models.AutoRule.active.is_(True))
    return q.order_by(models.AutoRule.priority.desc(), models.AutoRule.id).all()


def get_auto_rule(db: Session, rule_id: int) -> models.AutoRule | None:
    return db.get(models.AutoRule, rule_id)


def create_auto_rule(db: Session, data: schemas.AutoRuleIn) -> models.AutoRule:
    _validate_rule(db, data)
    obj = models.AutoRule(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_auto_rule(db: Session, rule_id: int, data: schemas.AutoRuleUpdate) -> models.AutoRule | None:
    obj = db.get(models.AutoRule, rule_id)
    if obj is None:
        return None
    _validate_rule(db, data, partial=True)
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


def deactivate_auto_rule(db: Session, rule_id: int) -> bool:
    obj = db.get(models.AutoRule, rule_id)
    if obj is None:
        return False
    obj.active = False
    db.commit()
    return True


def _validate_rule(db: Session, data: schemas.AutoRuleIn | schemas.AutoRuleUpdate, partial: bool = False) -> None:
    target = getattr(data, "target", None)
    category = getattr(data, "category", None)
    account_id = getattr(data, "account_id", None)
    # 仅当 target 实际要改分类/账户时才校验
    if target in ("category", "both") or (target is None and category is not None):
        if category:
            cat = crud_get_category(db, category)
            if cat is None or not cat.active:
                raise ValueError(f"分类不存在或已停用：{category}")
    if target in ("account", "both") or (target is None and account_id is not None):
        if account_id is not None:
            acc = db.get(models.Account, account_id)
            if acc is None or not acc.active:
                raise ValueError(f"账户不存在或已停用：id={account_id}")


def crud_get_category(db: Session, name: str) -> models.Category | None:
    return db.query(models.Category).filter(models.Category.name == name).first()


def rule_matches(rule: models.AutoRule, bill: models.Bill) -> bool:
    """多关键词（逗号分隔，OR 匹配）+ 多种匹配方式命中账单备注/分类"""
    kws = [k.strip().lower() for k in (rule.keyword or "").split(",") if k.strip()]
    if not kws:
        return False
    mode = rule.match_mode or "contains"
    return any(_match_one(kw, bill, mode) for kw in kws)


def _match_one(kw: str, bill: models.Bill, mode: str) -> bool:
    note = (bill.note or "").lower()
    cat = (bill.category or "").lower()
    hay = f"{note} {cat}"
    if mode == "regex":
        try:
            return re.search(kw, hay, re.IGNORECASE) is not None
        except re.error:
            return False
    if mode == "equals":
        return note == kw or cat == kw
    if mode == "startswith":
        return note.startswith(kw) or cat.startswith(kw)
    if mode == "endswith":
        return note.endswith(kw) or cat.endswith(kw)
    return kw in hay  # contains


def _bill_targets(rule: models.AutoRule, bill: models.Bill) -> dict:
    """规则对账单将要设置的目标字段（仅计算会变化的）"""
    changes: dict = {}
    if rule.target in ("category", "both") and rule.category and rule.category != bill.category:
        changes["category"] = rule.category
    if rule.target in ("account", "both") and rule.account_id and rule.account_id != bill.account_id:
        changes["account_id"] = rule.account_id
    return changes


def preview_auto_rules(
    db: Session, rule_id: int | None = None, unreviewed_only: bool = False
) -> list[schemas.RulePreviewOut]:
    """返回每条规则会命中的、且当前与目标不一致的账单"""
    rules = [r for r in list_auto_rules(db, include_inactive=True) if r.active]
    if rule_id is not None:
        rules = [r for r in rules if r.id == rule_id]
    out: list[schemas.RulePreviewOut] = []
    for rule in rules:
        q = db.query(models.Bill)
        if unreviewed_only:
            q = q.filter(models.Bill.reviewed.is_(False))
        matched = [b for b in q.all() if rule_matches(rule, b) and _bill_targets(rule, b)]
        # 仅返回前 50 条作为样例，total_matched 为实际命中总数（避免万级数据全量传输）
        sample = [schemas.BillOut.model_validate(b) for b in matched[:50]]
        out.append(
            schemas.RulePreviewOut(
                rule_id=rule.id,
                rule_name=rule.name,
                matched=sample,
                total_matched=len(matched),
            )
        )
    return out


def apply_auto_rules(db: Session, rule_id: int | None = None) -> schemas.ApplyResult:
    """应用规则到未对账账单（按优先级），变更写入操作日志以便回滚。"""
    rules = [r for r in list_auto_rules(db, include_inactive=True) if r.active]
    if rule_id is not None:
        rules = [r for r in rules if r.id == rule_id]
    updated = 0
    details: list[str] = []
    before_map: dict[int, dict] = {}
    after_map: dict[int, dict] = {}
    target_ids: list[int] = []

    for rule in rules:
        bills = db.query(models.Bill).filter(models.Bill.reviewed.is_(False)).all()
        for b in bills:
            if not rule_matches(rule, b):
                continue
            changes = _bill_targets(rule, b)
            if not changes:
                continue
            before_map[b.id] = {k: getattr(b, k) for k in changes}
            for k, v in changes.items():
                setattr(b, k, v)
            after_map[b.id] = changes
            target_ids.append(b.id)
            updated += 1
    if updated > 0:
        db.commit()
        _add_log(
            db,
            action="apply_auto_rule",
            target_type="bill",
            target_ids=target_ids,
            before_json=before_map,
            after_json=after_map,
        )
        details.append(f"已按 {len(rules)} 条规则更新 {updated} 笔账单")
    return schemas.ApplyResult(updated=updated, details=details)


# ---------- 四期：批量编辑 / 复制 ----------

def batch_update_bills(db: Session, ids: list[int], data: schemas.BatchUpdateIn) -> int:
    if not ids:
        return 0
    if data.category is not None:
        cat = crud_get_category(db, data.category)
        if cat is None or not cat.active:
            raise ValueError(f"分类不存在或已停用：{data.category}")
    if data.account_id is not None:
        acc = db.get(models.Account, data.account_id)
        if acc is None or not acc.active:
            raise ValueError(f"账户不存在或已停用：id={data.account_id}")
    bills = db.query(models.Bill).filter(models.Bill.id.in_(ids)).all()
    before_map: dict[int, dict] = {}
    after_map: dict[int, dict] = {}
    fields = {
        "category": data.category,
        "account_id": data.account_id,
        "date": data.date,
        "note": data.note,
        "reviewed": data.reviewed,
    }
    for b in bills:
        changes = {k: v for k, v in fields.items() if v is not None}
        if not changes:
            continue
        before_map[b.id] = {k: getattr(b, k) for k in changes}
        for k, v in changes.items():
            setattr(b, k, v)
        after_map[b.id] = changes
    db.commit()
    _add_log(
        db,
        action="batch_update",
        target_type="bill",
        target_ids=list(before_map.keys()),
        before_json=before_map,
        after_json=after_map,
    )
    return len(before_map)


def batch_duplicate_bills(
    db: Session,
    ids: list[int],
    reviewed: bool = True,
    target_account_id: int | None = None,
    target_date: date | None = None,
) -> int:
    if not ids:
        return 0
    src = db.query(models.Bill).filter(models.Bill.id.in_(ids)).all()
    created: list[models.Bill] = []
    for b in src:
        nb = models.Bill(
            date=target_date or b.date,
            type=b.type,
            amount=b.amount,
            category=b.category,
            note=b.note,
            account_id=target_account_id if target_account_id is not None else b.account_id,
            reviewed=reviewed,
            source="manual",
        )
        db.add(nb)
        created.append(nb)
    db.flush()
    db.commit()
    _add_log(
        db,
        action="batch_duplicate",
        target_type="bill",
        target_ids=[b.id for b in src],
        before_json={},
        after_json={"created_ids": [b.id for b in created]},
    )
    return len(created)


# ---------- 四期：操作日志 / 回滚 ----------

def _add_log(
    db: Session,
    *,
    action: str,
    target_type: str,
    target_ids: list[int],
    before_json: dict,
    after_json: dict,
) -> models.OperationLog:
    import json
    log = models.OperationLog(
        action=action,
        target_type=target_type,
        target_ids=json.dumps(target_ids, ensure_ascii=False),
        before_json=json.dumps(before_json, ensure_ascii=False, default=str),
        after_json=json.dumps(after_json, ensure_ascii=False, default=str),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def list_operation_logs(db: Session) -> list[models.OperationLog]:
    return (
        db.query(models.OperationLog)
        .order_by(models.OperationLog.id.desc())
        .limit(200)
        .all()
    )


def _log_summary(log: models.OperationLog) -> str:
    import json
    labels = {
        "batch_update": "批量修改账单",
        "apply_auto_rule": "应用自动规则",
        "batch_duplicate": "批量复制账单",
        "bill_create": "新增账单",
        "bill_update": "修改账单",
        "bill_delete": "删除账单",
    }
    base = labels.get(log.action, log.action)
    if log.action in ("batch_duplicate", "bill_create"):
        n = len((json.loads(log.after_json or "{}") or {}).get("created_ids", []))
        return f"{base}（新增 {n} 笔）"
    try:
        n = len(json.loads(log.target_ids or "[]") or [])
    except (json.JSONDecodeError, TypeError):
        n = 0
    return f"{base}（{n} 笔）"


def _coerce_field(field: str, value):
    """回滚时把 JSON 字符串还原为正确的字段类型（如 date）"""
    if field == "date" and isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return value


def rollback_operation(db: Session, log_id: int) -> bool:
    """回滚一次操作：
    - batch_duplicate / bill_create：删除生成的账单
    - bill_delete：按快照重建账单
    - batch_update / apply_auto_rule / bill_update：还原 before 字段
    """
    import json
    log = db.get(models.OperationLog, log_id)
    if log is None:
        return False
    action = log.action
    if action in ("batch_duplicate", "bill_create"):
        created_ids = (json.loads(log.after_json or "{}") or {}).get("created_ids", [])
        if created_ids:
            db.query(models.Bill).filter(models.Bill.id.in_(created_ids)).delete(
                synchronize_session=False
            )
    elif action == "bill_delete":
        before = json.loads(log.before_json or "{}") or {}
        for bid_str, snap in before.items():
            bid = int(bid_str)
            if db.get(models.Bill, bid) is not None:
                continue
            row = {k: _coerce_field(k, v) for k, v in snap.items()}
            db.add(models.Bill(id=bid, **row))
    else:
        before = json.loads(log.before_json or "{}") or {}
        for bid_str, fields in before.items():
            bid = int(bid_str)
            b = db.get(models.Bill, bid)
            if b is None:
                continue
            for k, v in fields.items():
                setattr(b, k, _coerce_field(k, v))
    db.delete(log)
    db.commit()
    return True


# ---------- 九期：净资产快照 ----------

def generate_net_worth_snapshot(db) -> dict:
    """生成今日净资产快照（幂等：当天已生成则跳过）"""
    today = _today()
    existing = db.query(models.NetWorthSnapshot).filter(
        models.NetWorthSnapshot.date == today
    ).first()
    if existing:
        return {"generated": False, "date": str(today), "id": existing.id}

    stats = get_statistics(db)
    snapshot = models.NetWorthSnapshot(
        date=today,
        total_assets=stats.total_assets,
        credit_debt=stats.credit_debt,
        net_worth=stats.total_assets,
        month_income=stats.month_income,
        month_expense=stats.month_expense,
    )
    db.add(snapshot)
    db.commit()
    return {"generated": True, "date": str(today), "id": snapshot.id}


def get_net_worth_snapshots(db, limit: int = 30) -> list[dict]:
    """获取最近 N 天的净资产快照（按日期降序）"""
    snapshots = (
        db.query(models.NetWorthSnapshot)
        .order_by(models.NetWorthSnapshot.date.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": s.id,
            "date": s.date.isoformat(),
            "total_assets": float(s.total_assets),
            "credit_debt": float(s.credit_debt),
            "net_worth": float(s.net_worth),
            "month_income": float(s.month_income),
            "month_expense": float(s.month_expense),
        }
        for s in reversed(snapshots)
    ]

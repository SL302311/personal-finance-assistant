"""个人记账助手 - FastAPI 入口（三期）

启动（在 personal-finance/backend 目录下）：
    uvicorn app.main:app --reload --port 8000

环境变量：
    ALLOWED_ORIGINS  逗号分隔的 CORS 白名单，默认 "*"（本地开发）
    FINANCE_DB       数据库文件路径
"""
import csv
import io
import os
from datetime import date, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager

from . import crud, models, schemas, update, importers
from .database import (
    Base, SessionLocal, engine, get_db, ensure_latest_database,
    backup_database, restore_database_from_file, list_backups,
    user_data_dir, backup_dir, DB_PATH,
)

# 启动时确保数据库结构最新（兼容旧库），并保证内置分类与默认账户存在
ensure_latest_database()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """九期：启动时自动生成当日净资产快照"""
    try:
        db = SessionLocal()
        crud.generate_net_worth_snapshot(db)
    except Exception:
        pass
    finally:
        try:
            db.close()
        except Exception:
            pass
    yield


app = FastAPI(title="个人记账助手 API", version="10.0.0", lifespan=lifespan)

_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _validate_category(db: Session, bill: schemas.BillBase) -> None:
    cat = crud.get_category_by_name(db, bill.category)
    if cat is None or not cat.active:
        raise HTTPException(status_code=400, detail=f"分类不存在或已停用：{bill.category}")
    if cat.type != "通用" and cat.type != bill.type:
        raise HTTPException(status_code=400, detail=f"分类「{bill.category}」不适用于{bill.type}")


def _validate_account(db: Session, account_id: int | None) -> None:
    if account_id is None:
        return
    acc = crud.get_account(db, account_id)
    if acc is None or not acc.active:
        raise HTTPException(status_code=400, detail=f"账户不存在或已停用：id={account_id}")


# ---------- 账单 ----------

@app.get("/api/bills", response_model=schemas.BillPage, summary="账单列表（筛选/搜索/分页）")
def list_bills(
    start: date | None = None,
    end: date | None = None,
    type: schemas.BillType | None = None,
    category: str | None = None,
    keyword: str | None = Query(default=None, max_length=50),
    account_id: int | None = None,
    reviewed: bool | None = None,  # 四期：对账状态筛选
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = crud.query_bills(
        db, start=start, end=end, type=type, category=category,
        keyword=keyword, account_id=account_id, reviewed=reviewed,
        page=page, page_size=page_size,
    )
    return schemas.BillPage(items=items, total=total, page=page, page_size=page_size)


@app.get("/api/bills/{bill_id}", response_model=schemas.BillOut, summary="账单详情")
def get_bill(bill_id: int, db: Session = Depends(get_db)):
    obj = crud.get_bill(db, bill_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="账单不存在")
    return obj


@app.post("/api/bills", response_model=schemas.BillOut, status_code=201, summary="新增账单")
def create_bill(bill: schemas.BillCreate, db: Session = Depends(get_db)):
    _validate_category(db, bill)
    _validate_account(db, bill.account_id)
    return crud.create_bill(db, bill)


@app.put("/api/bills/{bill_id}", response_model=schemas.BillOut, summary="修改账单")
def update_bill(bill_id: int, bill: schemas.BillUpdate, db: Session = Depends(get_db)):
    _validate_category(db, bill)
    _validate_account(db, bill.account_id)
    obj = crud.update_bill(db, bill_id, bill)
    if obj is None:
        raise HTTPException(status_code=404, detail="账单不存在")
    return obj


@app.delete("/api/bills/{bill_id}", status_code=204, summary="删除账单")
def delete_bill(bill_id: int, db: Session = Depends(get_db)):
    if not crud.delete_bill(db, bill_id):
        raise HTTPException(status_code=404, detail="账单不存在")


@app.post("/api/bills/batch-delete", response_model=schemas.BatchDeleteOut, summary="批量删除账单")
def batch_delete(data: schemas.BatchDeleteIn, db: Session = Depends(get_db)):
    return schemas.BatchDeleteOut(deleted=crud.batch_delete_bills(db, data.ids))


# ---------- 分类 ----------

@app.get("/api/categories", response_model=list[schemas.CategoryOut], summary="分类列表")
def list_categories(include_inactive: bool = False, db: Session = Depends(get_db)):
    return crud.list_categories(db, include_inactive=include_inactive)


@app.post("/api/categories", response_model=schemas.CategoryOut, status_code=201, summary="新增分类")
def create_category(data: schemas.CategoryIn, db: Session = Depends(get_db)):
    obj = crud.create_category(db, data)
    if obj is None:
        raise HTTPException(status_code=400, detail="分类名称已存在")
    return obj


@app.put("/api/categories/{cat_id}", response_model=schemas.CategoryOut, summary="修改分类")
def update_category(cat_id: int, data: schemas.CategoryUpdate, db: Session = Depends(get_db)):
    try:
        obj = crud.update_category(db, cat_id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if obj is None:
        raise HTTPException(status_code=404, detail="分类不存在")
    return obj


@app.delete("/api/categories/{cat_id}", summary="删除分类（被引用或内置则停用）")
def delete_category(cat_id: int, db: Session = Depends(get_db)):
    result = crud.delete_category(db, cat_id)
    if result is None:
        raise HTTPException(status_code=404, detail="分类不存在")
    return {"result": result}


# ---------- 预算 ----------

@app.get("/api/budgets", response_model=schemas.BudgetOverview, summary="月度预算概览")
def get_budgets(
    month: str = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
):
    month = month or date.today().strftime("%Y-%m")
    return crud.get_budget_overview(db, month)


@app.post("/api/budgets", response_model=schemas.BudgetOverview, summary="设置预算（amount=0 删除）")
def set_budget(data: schemas.BudgetIn, db: Session = Depends(get_db)):
    if data.category is not None:
        cat = crud.get_category_by_name(db, data.category)
        if cat is None:
            raise HTTPException(status_code=400, detail=f"分类不存在：{data.category}")
    crud.upsert_budget(db, data)
    return crud.get_budget_overview(db, data.month)


# ---------- 统计 / 报表 ----------

@app.get("/api/statistics", response_model=schemas.Statistics, summary="Dashboard 统计")
def statistics(db: Session = Depends(get_db)):
    return crud.get_statistics(db)


@app.get("/api/reports/monthly", response_model=schemas.MonthlyReport, summary="月度复盘报表")
def monthly_report(
    month: str = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
):
    month = month or date.today().strftime("%Y-%m")
    return crud.get_monthly_report(db, month)


# ---------- 账户（三期） ----------

@app.get("/api/accounts", response_model=list[schemas.AccountBalance], summary="账户列表（含实时余额）")
def list_accounts(include_inactive: bool = False, db: Session = Depends(get_db)):
    return crud.list_accounts_with_balance(db, include_inactive=include_inactive)


@app.post("/api/accounts", response_model=schemas.AccountBalance, status_code=201, summary="新增账户")
def create_account(data: schemas.AccountIn, db: Session = Depends(get_db)):
    obj = crud.create_account(db, data)
    if obj is None:
        raise HTTPException(status_code=400, detail="账户名称已存在")
    return schemas.AccountBalance(
        id=obj.id, name=obj.name, type=obj.type, opening_balance=obj.opening_balance,
        sort=obj.sort, active=obj.active, balance=crud.account_balance(db, obj),
        statement_day=obj.statement_day, payment_day=obj.payment_day,
    )


@app.put("/api/accounts/{account_id}", response_model=schemas.AccountBalance, summary="修改账户")
def update_account(account_id: int, data: schemas.AccountUpdate, db: Session = Depends(get_db)):
    try:
        obj = crud.update_account(db, account_id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if obj is None:
        raise HTTPException(status_code=404, detail="账户不存在")
    return schemas.AccountBalance(
        id=obj.id, name=obj.name, type=obj.type, opening_balance=obj.opening_balance,
        sort=obj.sort, active=obj.active, balance=crud.account_balance(db, obj),
        statement_day=obj.statement_day, payment_day=obj.payment_day,
    )


@app.delete("/api/accounts/{account_id}", summary="删除账户（被引用或默认账户则停用）")
def delete_account(account_id: int, db: Session = Depends(get_db)):
    result = crud.delete_account(db, account_id)
    if result is None:
        raise HTTPException(status_code=404, detail="账户不存在")
    return {"result": result}


# ---------- 转账（三期） ----------

@app.post("/api/transfers", response_model=schemas.TransferOut, status_code=201, summary="新增转账")
def create_transfer(data: schemas.TransferIn, db: Session = Depends(get_db)):
    if data.from_account_id == data.to_account_id:
        raise HTTPException(status_code=400, detail="转出与转入账户不能相同")
    _validate_account(db, data.from_account_id)
    _validate_account(db, data.to_account_id)
    return crud.create_transfer(db, data)


@app.get("/api/transfers", response_model=list[schemas.TransferOut], summary="转账记录")
def list_transfers(
    start: date | None = None,
    end: date | None = None,
    account_id: int | None = None,
    db: Session = Depends(get_db),
):
    return crud.query_transfers(db, start=start, end=end, account_id=account_id)


@app.delete("/api/transfers/{transfer_id}", status_code=204, summary="删除转账")
def delete_transfer(transfer_id: int, db: Session = Depends(get_db)):
    if not crud.delete_transfer(db, transfer_id):
        raise HTTPException(status_code=404, detail="转账记录不存在")


# ---------- 周期账单（三期） ----------

def _validate_recurring(db: Session, data: schemas.RecurringIn | schemas.RecurringUpdate) -> None:
    if getattr(data, "category", None):
        cat = crud.get_category_by_name(db, data.category)
        if cat is None or not cat.active:
            raise HTTPException(status_code=400, detail=f"分类不存在或已停用：{data.category}")
        t = getattr(data, "type", None)
        if t and cat.type != "通用" and cat.type != t:
            raise HTTPException(status_code=400, detail=f"分类「{data.category}」不适用于{t}")
    if getattr(data, "account_id", None) is not None:
        _validate_account(db, data.account_id)
    if getattr(data, "frequency", None) == "自定义" and not getattr(data, "interval_days", None):
        raise HTTPException(status_code=400, detail="自定义频率必须提供 interval_days")


@app.get("/api/recurring-rules", response_model=list[schemas.RecurringOut], summary="周期账单规则")
def list_recurring(include_inactive: bool = True, db: Session = Depends(get_db)):
    return crud.list_recurring(db, include_inactive=include_inactive)


@app.post("/api/recurring-rules", response_model=schemas.RecurringOut, status_code=201, summary="新增周期规则")
def create_recurring(data: schemas.RecurringIn, db: Session = Depends(get_db)):
    _validate_recurring(db, data)
    return crud.create_recurring(db, data)


@app.put("/api/recurring-rules/{rule_id}", response_model=schemas.RecurringOut, summary="修改周期规则")
def update_recurring(rule_id: int, data: schemas.RecurringUpdate, db: Session = Depends(get_db)):
    _validate_recurring(db, data)
    obj = crud.update_recurring(db, rule_id, data)
    if obj is None:
        raise HTTPException(status_code=404, detail="规则不存在")
    return obj


@app.delete("/api/recurring-rules/{rule_id}", summary="停用周期规则")
def delete_recurring(rule_id: int, db: Session = Depends(get_db)):
    if not crud.deactivate_recurring(db, rule_id):
        raise HTTPException(status_code=404, detail="规则不存在")
    return {"result": "deactivated"}


@app.post("/api/recurring-rules/run-due", response_model=schemas.RunDueResult, summary="生成到期账单（幂等）")
def run_due(db: Session = Depends(get_db)):
    return crud.run_due_recurring(db)


# ---------- 四期：常用模板 ----------

@app.get("/api/templates", response_model=list[schemas.BillTemplateOut], summary="模板列表")
def list_templates(
    include_inactive: bool = False,
    account_id: int | None = None,
    db: Session = Depends(get_db),
):
    return crud.list_templates(db, include_inactive=include_inactive, account_id=account_id)


@app.post("/api/templates", response_model=schemas.BillTemplateOut, status_code=201, summary="新增模板")
def create_template(data: schemas.BillTemplateIn, db: Session = Depends(get_db)):
    return crud.create_template(db, data)


@app.put("/api/templates/{template_id}", response_model=schemas.BillTemplateOut, summary="修改模板")
def update_template(template_id: int, data: schemas.BillTemplateUpdate, db: Session = Depends(get_db)):
    obj = crud.update_template(db, template_id, data)
    if obj is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    return obj


@app.delete("/api/templates/{template_id}", summary="停用模板")
def delete_template(template_id: int, db: Session = Depends(get_db)):
    if not crud.delete_template(db, template_id):
        raise HTTPException(status_code=404, detail="模板不存在")
    return {"result": "deactivated"}


@app.post("/api/templates/{template_id}/create-bill", response_model=schemas.BillOut, status_code=201, summary="用模板生成账单")
def create_from_template(
    template_id: int, data: schemas.CreateBillFromTemplateIn | None = None, db: Session = Depends(get_db)
):
    bill = crud.create_bill_from_template(
        db, template_id,
        date=data.date if data else None,
        note=data.note if data else None,
        account_id=data.account_id if data else None,
    )
    if bill is None:
        raise HTTPException(status_code=404, detail="模板不存在或已停用")
    return bill


# ---------- 四期：自动分类规则 ----------

@app.get("/api/auto-rules", response_model=list[schemas.AutoRuleOut], summary="自动规则列表")
def list_auto_rules(include_inactive: bool = False, db: Session = Depends(get_db)):
    return crud.list_auto_rules(db, include_inactive=include_inactive)


@app.post("/api/auto-rules", response_model=schemas.AutoRuleOut, status_code=201, summary="新增自动规则")
def create_auto_rule(data: schemas.AutoRuleIn, db: Session = Depends(get_db)):
    try:
        return crud.create_auto_rule(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/auto-rules/{rule_id}", response_model=schemas.AutoRuleOut, summary="修改自动规则")
def update_auto_rule(rule_id: int, data: schemas.AutoRuleUpdate, db: Session = Depends(get_db)):
    try:
        obj = crud.update_auto_rule(db, rule_id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if obj is None:
        raise HTTPException(status_code=404, detail="规则不存在")
    return obj


@app.delete("/api/auto-rules/{rule_id}", summary="停用自动规则")
def delete_auto_rule(rule_id: int, db: Session = Depends(get_db)):
    if not crud.deactivate_auto_rule(db, rule_id):
        raise HTTPException(status_code=404, detail="规则不存在")
    return {"result": "deactivated"}


@app.post("/api/auto-rules/preview", response_model=list[schemas.RulePreviewOut], summary="预览规则会命中的账单")
def preview_auto_rules(data: schemas.RulePreviewIn, db: Session = Depends(get_db)):
    return crud.preview_auto_rules(db, rule_id=data.rule_id, unreviewed_only=data.unreviewed_only)


@app.post("/api/auto-rules/apply", response_model=schemas.ApplyResult, summary="应用规则到未对账账单")
def apply_auto_rules(data: schemas.RulePreviewIn | None = None, db: Session = Depends(get_db)):
    rule_id = data.rule_id if data else None
    r = crud.apply_auto_rules(db, rule_id=rule_id)
    if r.updated == 0:
        r.details.append("没有需要更新的未对账账单")
    return r


# ---------- 四期：批量编辑 / 复制 ----------

@app.post("/api/bills/batch-update", response_model=schemas.BatchUpdateOut, summary="批量修改账单")
def batch_update(data: schemas.BatchUpdateIn, db: Session = Depends(get_db)):
    try:
        updated = crud.batch_update_bills(db, data.ids, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return schemas.BatchUpdateOut(updated=updated)


@app.post("/api/bills/batch-duplicate", response_model=schemas.BatchDuplicateOut, summary="批量复制账单")
def batch_duplicate(data: schemas.BatchDuplicateIn, db: Session = Depends(get_db)):
    return schemas.BatchDuplicateOut(
        created=crud.batch_duplicate_bills(
            db, data.ids, reviewed=data.reviewed,
            target_account_id=data.target_account_id, target_date=data.target_date,
        )
    )


# ---------- 四期：操作日志 / 回滚 ----------

@app.get("/api/operation-logs", response_model=list[schemas.OperationLogOut], summary="操作日志列表")
def operation_logs(db: Session = Depends(get_db)):
    import json
    out = []
    for log in crud.list_operation_logs(db):
        try:
            target_ids = json.loads(log.target_ids or "[]")
        except (json.JSONDecodeError, TypeError):
            target_ids = []
        out.append(schemas.OperationLogOut(
            id=log.id,
            action=log.action,
            target_type=log.target_type,
            target_ids=target_ids,
            created_at=log.created_at.strftime("%Y-%m-%d %H:%M:%S") if log.created_at else "",
            summary=crud._log_summary(log),
        ))
    return out


@app.post("/api/operation-logs/{log_id}/rollback", summary="回滚一次操作")
def rollback(log_id: int, db: Session = Depends(get_db)):
    if not crud.rollback_operation(db, log_id):
        raise HTTPException(status_code=404, detail="日志不存在")
    return {"result": "rolled_back"}


# ---------- CSV 导入导出 ----------

CSV_HEADERS = ["日期", "类型", "金额", "分类", "备注"]
CSV_HEADERS_V3 = CSV_HEADERS + ["账户"]


@app.get("/api/export/csv", summary="导出账单 CSV")
def export_csv(
    start: date | None = None,
    end: date | None = None,
    type: schemas.BillType | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    items, _ = crud.query_bills(
        db, start=start, end=end, type=type, category=category, page=1, page_size=100_000
    )
    acc_names = {a.id: a.name for a in db.query(models.Account).all()}
    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM，Excel 兼容
    writer = csv.writer(buf)
    writer.writerow(CSV_HEADERS_V3)
    for b in items:
        writer.writerow([
            b.date.isoformat(), b.type, f"{b.amount:.2f}", b.category, b.note,
            acc_names.get(b.account_id, ""),
        ])
    buf.seek(0)
    filename = f"bills_{date.today().isoformat()}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/import/csv", response_model=schemas.ImportResult, summary="导入账单 CSV")
async def import_csv(file: UploadFile, db: Session = Depends(get_db)):
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("gbk")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="文件编码不支持，请使用 UTF-8 或 GBK")

    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if not rows:
        raise HTTPException(status_code=400, detail="文件为空")
    header = [c.strip() for c in rows[0]]
    # 兼容 v2（5 列）与 v3（6 列，含账户）
    if header[:6] == CSV_HEADERS_V3:
        has_account_col = True
    elif header[:5] == CSV_HEADERS:
        has_account_col = False
    else:
        raise HTTPException(
            status_code=400, detail=f"表头不匹配，应为：{','.join(CSV_HEADERS_V3)}（账户列可省略）"
        )

    valid_cats = {c.name: c for c in crud.list_categories(db, include_inactive=True)}
    accounts_by_name = {a.name: a for a in db.query(models.Account).all()}
    default_account = crud.ensure_default_account(db)
    imported = skipped = 0
    errors: list[str] = []
    for lineno, row in enumerate(rows[1:], start=2):
        try:
            if len(row) < 4:
                raise ValueError("列数不足")
            d = datetime.strptime(row[0].strip(), "%Y-%m-%d").date()
            t = row[1].strip()
            if t not in ("收入", "支出"):
                raise ValueError(f"类型无效：{t}")
            amount = float(row[2])
            if amount <= 0:
                raise ValueError("金额必须大于 0")
            cat_name = row[3].strip()
            cat = valid_cats.get(cat_name)
            if cat is None:
                raise ValueError(f"分类不存在：{cat_name}")
            if cat.type != "通用" and cat.type != t:
                raise ValueError(f"分类「{cat_name}」不适用于{t}")
            note = row[4].strip() if len(row) > 4 else ""

            # 账户列：v3 有则按名匹配（找不到报错）；v2 或空值 → 默认账户
            account_id = default_account.id
            if has_account_col and len(row) > 5 and row[5].strip():
                acc = accounts_by_name.get(row[5].strip())
                if acc is None:
                    raise ValueError(f"账户不存在：{row[5].strip()}")
                account_id = acc.id

            # 重复判定：日期+类型+金额+分类+备注+账户 完全一致（四期：纳入账户维度）
            dup, _total = crud.query_bills(
                db, start=d, end=d, type=t, category=cat_name, account_id=account_id,
                page=1, page_size=100,
            )
            if any(
                x.amount == amount and x.note == note and (x.account_id or default_account.id) == account_id
                for x in dup
            ):
                skipped += 1
                continue
            bill = schemas.BillCreate(
                date=d, type=t, amount=amount, category=cat_name, note=note, account_id=account_id
            )
            obj = crud.create_bill(db, bill)
            # 导入账单默认未对账、来源标记为 import（四期）
            obj.reviewed = False
            obj.source = "import"
            db.commit()
            imported += 1
        except (ValueError, IndexError) as e:
            errors.append(f"第 {lineno} 行：{e}")
    # 导入后自动套用规则（安静执行，不写日志，保持导入记录干净）
    try:
        crud.apply_auto_rules(db)
    except Exception:
        pass
    return schemas.ImportResult(imported=imported, skipped=skipped, errors=errors)


# ---------- 健康检查 / 桌面静态托管（五期） ----------

@app.get("/api/health", summary="健康检查（启动器探测后端就绪）")
def health():
    return {"status": "ok", "version": app.version}


# ---------- 六期：数据备份 / 恢复 / 关于 / 更新 ----------

@app.post("/api/backup", summary="立即备份账本（时间点快照）")
def backup():
    try:
        path = backup_database()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"备份失败：{e}")
    return {"ok": True, "name": path.name, "size": path.stat().st_size, "path": str(path)}


@app.get("/api/backups", summary="列出已有备份")
def backups():
    return {"items": list_backups()}


@app.post("/api/restore", summary="从备份文件恢复账本（会先自动备份当前库）")
async def restore(file: UploadFile = File(...)):
    import tempfile

    suffix = ".db"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp_path = Path(tmp.name)
    try:
        data = await file.read()
        tmp.write(data)
        tmp.close()
        if not str(file.filename or "").lower().endswith(".db"):
            # 仍允许，只要内容是合法 SQLite（下方会校验）
            pass
        restore_database_from_file(tmp_path)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"恢复失败：{e}")
    finally:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass
    return {"ok": True}


# ---------- 九期：同步包 ----------

@app.get("/api/sync/export", summary="导出 Sync Package v1（完整同步包）")
def sync_export(db: Session = Depends(get_db)):
    from .sync import export_package
    return export_package(db, device_id=os.environ.get("SYNC_DEVICE_ID"))


@app.post("/api/sync/import", summary="导入 Sync Package v1（按 uuid + updated_at 合并）")
def sync_import(pkg: dict, db: Session = Depends(get_db)):
    from .sync import import_package
    result = import_package(db, pkg)
    return result


@app.post("/api/sync/preview", summary="预览同步包导入结果（dry-run，不写入数据）")
def sync_preview(pkg: dict, db: Session = Depends(get_db)):
    from .sync import import_package
    try:
        result = import_package(db, pkg)
        db.rollback()
        return result
    except Exception:
        db.rollback()
        raise


# ---------- 九期：智能导入 ----------

@app.post("/api/import/parse", summary="解析导入文件，返回候选账单（含分类建议）")
async def parse_import(file: UploadFile = File(...)):
    content = await file.read()
    text = content.decode("utf-8", errors="replace")
    candidates = importers.parse_file(text, file.filename or "")
    classified = importers.classify_candidates(candidates)
    return {"candidates": classified, "total": len(classified)}


@app.post("/api/import/confirm", summary="确认导入候选账单（写入 bills 表）")
def confirm_import(candidates: list[dict], db: Session = Depends(get_db)):
    created = 0
    errors: list[str] = []
    for cand in candidates:
        try:
            bill_data = schemas.BillCreate(
                date=cand["date"],
                type=cand.get("type", "支出"),
                amount=float(cand["amount"]),
                category=cand.get("category", "其他"),
                note=str(cand.get("note", "")),
                account_id=None,
            )
            crud.create_bill(db, bill_data)
            created += 1
        except Exception as e:
            errors.append(f"{cand.get('date', '')} {cand.get('note', '')}: {e}")
    db.commit()
    return {"imported": created, "errors": errors}


# ---------- 九期：净资产快照 ----------

@app.post("/api/net-worth/snapshot", summary="生成当日净资产快照（幂等，已生成则跳过）")
def take_snapshot(db: Session = Depends(get_db)):
    return crud.generate_net_worth_snapshot(db)


@app.get("/api/net-worth/snapshots", summary="获取净资产快照趋势（默认最近 30 天）")
def list_snapshots(limit: int = 30, db: Session = Depends(get_db)):
    return crud.get_net_worth_snapshots(db, limit=limit)


@app.get("/api/about", summary="关于：版本 / 数据库路径 / 数据目录")
def about():
    return {
        "version": app.version,
        "db_path": str(DB_PATH),
        "data_dir": str(user_data_dir()),
        "backup_dir": str(backup_dir()),
        "desktop": os.environ.get("FINANCE_DESKTOP") == "1",
    }


@app.get("/api/check-update", summary="检查更新（无更新服务器时返回 disabled）")
def check_update():
    return update.check_update(current_version=app.version)


def _resolve_frontend_dist() -> str | None:
    """定位前端生产构建产物 frontend/dist（开发态或打包态均可）"""
    env = os.environ.get("FINANCE_FRONTEND_DIST")
    if env and os.path.isdir(env):
        return env
    cand = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if cand.is_dir():
        return str(cand)
    return None


# 桌面模式：托管前端静态资源，非 /api 路径回退 index.html（五期）
if os.environ.get("FINANCE_DESKTOP") == "1":
    _dist = _resolve_frontend_dist()
    if _dist:
        from fastapi.staticfiles import StaticFiles
        from fastapi.responses import FileResponse

        _index = os.path.join(_dist, "index.html")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api"):
                raise HTTPException(status_code=404, detail="Not Found")
            file_path = os.path.join(_dist, full_path)
            if os.path.isfile(file_path):
                return FileResponse(file_path)
            return FileResponse(_index)
    else:
        print("[warn] FINANCE_DESKTOP=1 但未找到 frontend/dist，将仅提供 API")

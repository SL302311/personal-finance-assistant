"""四期测试：常用模板 / 自动分类规则 / 批量编辑 / 操作日志回滚 / CSV 判重纳入账户"""
from datetime import date

from app.database import SessionLocal
from app.models import Bill


def _mk_bill(db, **kw):
    """直接落库一笔账单（默认未对账），用于规则/批量类测试"""
    b = Bill(
        date=kw.get("date", date(2026, 7, 10)),
        type=kw.get("type", "支出"),
        amount=kw.get("amount", 50.5),
        category=kw.get("category", "餐饮"),
        note=kw.get("note", "x"),
        account_id=kw.get("account_id"),
        reviewed=kw.get("reviewed", False),
        source=kw.get("source", "manual"),
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


# ---------- 常用模板 ----------

def test_template_crud_and_generate(client):
    r = client.post(
        "/api/templates",
        json={"name": "咖啡", "type": "支出", "amount": 18, "category": "餐饮", "note": "工作日"},
    )
    assert r.status_code == 201, r.text
    t = r.json()
    tid = t["id"]
    assert t["active"] is True

    # 列表可见
    lst = client.get("/api/templates").json()
    assert any(x["id"] == tid for x in lst)

    # 修改
    r = client.put(f"/api/templates/{tid}", json={"amount": 20})
    assert r.status_code == 200 and r.json()["amount"] == 20

    # 用模板生成账单
    r = client.post(f"/api/templates/{tid}/create-bill", json={"date": "2026-07-15"})
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["source"] == "template"
    assert b["template_id"] == tid
    assert b["amount"] == 20
    assert b["category"] == "餐饮"

    # 停用后列表不可见
    r = client.delete(f"/api/templates/{tid}")
    assert r.status_code == 200
    lst = client.get("/api/templates").json()
    assert all(x["id"] != tid for x in lst)


# ---------- 自动分类规则 ----------

def test_auto_rule_preview_and_apply(client):
    db = SessionLocal()
    try:
        # 两笔未对账：一笔备注命中「星巴克」，一笔不命中
        hit = _mk_bill(db, note="星巴克拿铁", category="其他", reviewed=False)
        miss = _mk_bill(db, note="普通午餐", category="餐饮", reviewed=False)
        hit_id, miss_id = hit.id, miss.id
    finally:
        db.close()

    # 规则：备注含「星巴克」→ 改为 餐饮
    r = client.post(
        "/api/auto-rules",
        json={"name": "星巴克归类", "keyword": "星巴克", "target": "category", "category": "餐饮", "priority": 10},
    )
    assert r.status_code == 201, r.text
    rid = r.json()["id"]

    # 预览：仅命中 hit 一笔
    prev = client.post("/api/auto-rules/preview", json={"rule_id": rid, "unreviewed_only": True}).json()
    assert len(prev) == 1
    assert prev[0]["total_matched"] == 1
    assert prev[0]["matched"][0]["id"] == hit_id

    # 应用
    app = client.post("/api/auto-rules/apply").json()
    assert app["updated"] == 1

    # 验证 hit 分类被改、miss 不变
    r = client.get(f"/api/bills/{hit_id}").json()
    assert r["category"] == "餐饮"
    r = client.get(f"/api/bills/{miss_id}").json()
    assert r["category"] == "餐饮"  # 原本就是餐饮，无变化但仍为餐饮

    # 已对账的账单不被规则再次触碰
    db = SessionLocal()
    try:
        _mk_bill(db, note="星巴克新品", category="其他", reviewed=True)
    finally:
        db.close()
    app2 = client.post("/api/auto-rules/apply").json()
    assert app2["updated"] == 0


# ---------- 批量修改 + 回滚 ----------

def test_batch_update_and_rollback(client):
    db = SessionLocal()
    try:
        b1 = _mk_bill(db, category="其他", reviewed=False)
        b2 = _mk_bill(db, category="其他", reviewed=False)
        b1_id, b2_id = b1.id, b2.id
    finally:
        db.close()

    r = client.post(
        "/api/bills/batch-update",
        json={"ids": [b1_id, b2_id], "category": "餐饮", "reviewed": True},
    )
    assert r.status_code == 200 and r.json()["updated"] == 2

    # 两笔都被改
    assert client.get(f"/api/bills/{b1_id}").json()["category"] == "餐饮"
    assert client.get(f"/api/bills/{b2_id}").json()["category"] == "餐饮"

    # 操作日志存在，回滚后还原
    logs = client.get("/api/operation-logs").json()
    assert any(l["action"] == "batch_update" for l in logs)
    log = next(l for l in logs if l["action"] == "batch_update")
    rb = client.post(f"/api/operation-logs/{log['id']}/rollback")
    assert rb.status_code == 200

    assert client.get(f"/api/bills/{b1_id}").json()["category"] == "其他"
    assert client.get(f"/api/bills/{b2_id}").json()["category"] == "其他"


# ---------- 批量复制 + 回滚 ----------

def test_batch_duplicate_and_rollback(client):
    db = SessionLocal()
    try:
        b1 = _mk_bill(db, amount=12.0)
        b2 = _mk_bill(db, amount=12.0)
        b1_id, b2_id = b1.id, b2.id
    finally:
        db.close()

    r = client.post("/api/bills/batch-duplicate", json={"ids": [b1_id, b2_id], "reviewed": True})
    assert r.status_code == 200 and r.json()["created"] == 2

    # 回滚应删除复制出的账单
    logs = client.get("/api/operation-logs").json()
    log = next(l for l in logs if l["action"] == "batch_duplicate")
    before = client.get("/api/bills", params={"page": 1, "page_size": 100}).json()["total"]
    rb = client.post(f"/api/operation-logs/{log['id']}/rollback")
    assert rb.status_code == 200
    after = client.get("/api/bills", params={"page": 1, "page_size": 100}).json()["total"]
    assert after == before - 2


# ---------- CSV 导入判重纳入账户维度 ----------

def test_csv_dedup_by_account(client):
    # 建第二个账户
    r = client.post("/api/accounts", json={"name": "招行", "type": "储蓄卡", "opening_balance": 0})
    assert r.status_code == 201
    acc2 = r.json()["id"]

    def upload(rows: str) -> dict:
        import io

        return client.post(
            "/api/import/csv",
            files={"file": ("t.csv", rows.encode("utf-8"), "text/csv")},
        ).json()

    header = "日期,类型,金额,分类,备注,账户"

    # 1) 不同账户首次导入 → 计入
    res = upload(f"{header}\n2026-07-10,支出,50.5,餐饮,星巴克A,招行\n")
    assert res["imported"] == 1 and res["skipped"] == 0

    # 2) 同一账户重复导入 → 跳过
    res = upload(f"{header}\n2026-07-10,支出,50.5,餐饮,星巴克A,招行\n")
    assert res["skipped"] == 1 and res["imported"] == 0

    # 3) 换账户（默认账户）再导入同样内容 → 应再次计入（账户维度不同）
    res = upload(f"{header}\n2026-07-10,支出,50.5,餐饮,星巴克A,\n")
    assert res["imported"] == 1

    # 4) 导入账单默认未对账、来源为 import
    bills = client.get("/api/bills", params={"page": 1, "page_size": 100}).json()["items"]
    imported = [b for b in bills if b["note"] == "星巴克A"]
    assert len(imported) == 2
    assert all(b["source"] == "import" and b["reviewed"] is False for b in imported)


# ---------- 默认账户受保护 ----------

def test_default_account_protected(client):
    # 默认账户 id=1，删除应被拦截
    r = client.delete("/api/accounts/1")
    assert r.status_code == 200
    body = r.json()
    assert body.get("result") == "protected"
    # 仍可被查询到（未被删除）
    accounts = client.get("/api/accounts").json()
    assert any(a["id"] == 1 and a["name"] == "默认账户" for a in accounts)


# ---------- 对账状态筛选 ----------

def test_reviewed_filter(client):
    db = SessionLocal()
    try:
        _mk_bill(db, reviewed=False, note="未对账x")
        _mk_bill(db, reviewed=True, note="已对账x")
    finally:
        db.close()

    unreviewed = client.get("/api/bills", params={"reviewed": "false", "page": 1, "page_size": 100}).json()
    assert all(b["reviewed"] is False for b in unreviewed["items"])
    assert any(b["note"] == "未对账x" for b in unreviewed["items"])
    assert not any(b["note"] == "已对账x" for b in unreviewed["items"])

"""四期增强 / 五期相关后端测试：
- 自动规则匹配模式（contains/equals/regex）与多关键词
- 批量复制支持目标账户 / 日期
- 普通账单 CRUD 写入操作日志且可回滚
- 模板按账户隔离
- 规则预览返回总数（样例上限 50）
"""
from datetime import date


def _post_bill(client, **kw):
    payload = {
        "date": kw.get("date", "2026-07-10"),
        "type": kw.get("type", "支出"),
        "amount": kw.get("amount", 50.5),
        "category": kw.get("category", "餐饮"),
        "note": kw.get("note", "x"),
    }
    if "account_id" in kw:
        payload["account_id"] = kw["account_id"]
    r = client.post("/api/bills", json=payload)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- 自动规则：匹配模式 + 多关键词 ----------

def test_rule_multi_keyword_and_match_mode(client):
    b1 = _post_bill(client, note="星巴克咖啡", category="其他")
    b2 = _post_bill(client, note="瑞幸拿铁", category="其他")
    b3 = _post_bill(client, note="家常午饭", category="其他")
    rule = client.post(
        "/api/auto-rules",
        json={
            "name": "咖啡连锁",
            "keyword": "星巴克,瑞幸",
            "match_mode": "contains",
            "target": "category",
            "category": "餐饮",
        },
    )
    assert rule.status_code == 201, rule.text
    preview = client.post("/api/auto-rules/preview", json={"rule_id": rule.json()["id"]}).json()
    assert preview[0]["total_matched"] == 2
    # 改成正则
    client.put(
        f"/api/auto-rules/{rule.json()['id']}",
        json={"keyword": "星巴克-\\d+", "match_mode": "regex"},
    )
    b4 = _post_bill(client, note="星巴克-9981", category="其他")
    preview2 = client.post("/api/auto-rules/preview", json={"rule_id": rule.json()["id"]}).json()
    assert preview2[0]["total_matched"] == 1
    # 改成 equals（必须完全等于关键词）
    client.put(
        f"/api/auto-rules/{rule.json()['id']}",
        json={"keyword": "星巴克-9981", "match_mode": "equals"},
    )
    preview3 = client.post("/api/auto-rules/preview", json={"rule_id": rule.json()["id"]}).json()
    assert preview3[0]["total_matched"] == 1
    # “星巴克咖啡”不再等于“星巴克-9981”
    b1_id = b1["id"]
    preview3_ids = {m["id"] for m in preview3[0]["matched"]}
    assert b1_id not in preview3_ids


# ---------- 批量复制：目标账户 / 日期 ----------

def test_batch_duplicate_target_account_and_date(client):
    b = _post_bill(client, note="原始账单", category="餐饮")
    acc = client.post("/api/accounts", json={"name": "招行卡", "type": "储蓄卡", "opening_balance": 0})
    assert acc.status_code == 201, acc.text
    acc_id = acc.json()["id"]

    r = client.post(
        "/api/bills/batch-duplicate",
        json={"ids": [b["id"]], "target_account_id": acc_id, "target_date": "2026-01-01"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 1

    bills = client.get("/api/bills").json()["items"]
    dupes = [x for x in bills if x["id"] != b["id"]]
    assert len(dupes) == 1
    assert dupes[0]["account_id"] == acc_id
    assert dupes[0]["date"] == "2026-01-01"


# ---------- 普通账单 CRUD 日志 + 回滚 ----------

def test_bill_crud_logging_and_rollback(client):
    b = _post_bill(client, category="餐饮", note="待删账单")
    bid = b["id"]
    # 修改
    upd = client.put(f"/api/bills/{bid}", json={**{
        "date": "2026-07-10", "type": "支出", "amount": 88.0, "category": "交通", "note": "改后",
    }})
    assert upd.status_code == 200, upd.text
    # 删除
    dele = client.delete(f"/api/bills/{bid}")
    assert dele.status_code == 204, dele.text

    logs = client.get("/api/operation-logs").json()
    actions = [l["action"] for l in logs]
    assert "bill_create" in actions
    assert "bill_update" in actions
    assert "bill_delete" in actions

    # 回滚删除 → 账单应被重建
    del_log = [l for l in logs if l["action"] == "bill_delete"][0]
    rb = client.post(f"/api/operation-logs/{del_log['id']}/rollback")
    assert rb.status_code == 200, rb.text
    got = client.get(f"/api/bills/{bid}")
    assert got.status_code == 200, got.text
    assert got.json()["category"] == "交通"  # 回滚删除使用的是删除前快照（分类=交通）


def test_bill_create_rollback_deletes_bill(client):
    b = _post_bill(client, note="可回滚创建")
    bid = b["id"]
    logs = client.get("/api/operation-logs").json()
    create_log = [l for l in logs if l["action"] == "bill_create"][0]
    client.post(f"/api/operation-logs/{create_log['id']}/rollback")
    assert client.get(f"/api/bills/{bid}").status_code == 404


# ---------- 模板按账户隔离 ----------

def test_template_account_isolation(client):
    acc = client.post("/api/accounts", json={"name": "招行卡", "type": "储蓄卡", "opening_balance": 0})
    acc_id = acc.json()["id"]
    t_acc = client.post(
        "/api/templates",
        json={"name": "招行早餐", "type": "支出", "amount": 10, "category": "餐饮", "account_id": acc_id},
    )
    assert t_acc.status_code == 201, t_acc.text
    t_general = client.post(
        "/api/templates",
        json={"name": "通用早餐", "type": "支出", "amount": 8, "category": "餐饮"},
    )
    assert t_general.status_code == 201, t_general.text

    listed = client.get(f"/api/templates?account_id={acc_id}").json()
    ids = {t["id"] for t in listed}
    assert t_acc.json()["id"] in ids and t_general.json()["id"] in ids

    listed2 = client.get("/api/templates?account_id=1").json()  # 默认账户只看通用模板
    ids2 = {t["id"] for t in listed2}
    assert t_general.json()["id"] in ids2 and t_acc.json()["id"] not in ids2


# ---------- 规则预览：总数 + 样例上限 ----------

def test_preview_total_and_sample_cap(client):
    for i in range(55):
        _post_bill(client, note=f"阿里{i}", category="其他")
    rule = client.post(
        "/api/auto-rules",
        json={"name": "阿里系列", "keyword": "阿里", "match_mode": "contains", "target": "category", "category": "餐饮"},
    )
    preview = client.post("/api/auto-rules/preview", json={"rule_id": rule.json()["id"]}).json()
    assert preview[0]["total_matched"] == 55
    assert len(preview[0]["matched"]) <= 50

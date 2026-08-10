"""后端 API 测试：账单 CRUD / 筛选分页 / 分类 / 预算 / 报表 / CSV"""
import io

from conftest import make_bill


# ---------- 账单 CRUD ----------

class TestBillCrud:
    def test_create_and_get(self, client):
        bill = make_bill(client, amount=88.88)
        assert bill["amount"] == 88.88  # 分存储往返无精度损失
        got = client.get(f"/api/bills/{bill['id']}").json()
        assert got == bill

    def test_amount_precision(self, client):
        """0.1+0.2 类浮点陷阱：分存储应精确"""
        bill = make_bill(client, amount=0.3)
        assert bill["amount"] == 0.3

    def test_create_invalid(self, client):
        r = client.post("/api/bills", json={
            "date": "2026-07-10", "type": "支出", "amount": -1,
            "category": "餐饮", "note": "",
        })
        assert r.status_code == 422  # 金额必须 > 0

        r = client.post("/api/bills", json={
            "date": "2026-07-10", "type": "支出", "amount": 10,
            "category": "不存在", "note": "",
        })
        assert r.status_code == 400  # 分类不存在

        r = client.post("/api/bills", json={
            "date": "2026-07-10", "type": "支出", "amount": 10,
            "category": "工资", "note": "",
        })
        assert r.status_code == 400  # 工资是收入分类，不适用于支出

    def test_update_delete(self, client):
        bill = make_bill(client)
        r = client.put(f"/api/bills/{bill['id']}", json={
            "date": "2026-07-11", "type": "收入", "amount": 100,
            "category": "工资", "note": "改",
        })
        assert r.status_code == 200
        assert r.json()["type"] == "收入"

        assert client.delete(f"/api/bills/{bill['id']}").status_code == 204
        assert client.delete(f"/api/bills/{bill['id']}").status_code == 404

    def test_batch_delete(self, client):
        ids = [make_bill(client)["id"] for _ in range(3)]
        r = client.post("/api/bills/batch-delete", json={"ids": ids + [9999]})
        assert r.json()["deleted"] == 3
        assert client.get("/api/bills").json()["total"] == 0


# ---------- 筛选 / 搜索 / 分页 ----------

class TestBillQuery:
    def _seed(self, client):
        make_bill(client, date="2026-07-01", category="餐饮", note="早餐", amount=10)
        make_bill(client, date="2026-07-15", category="交通", note="打车", amount=30)
        make_bill(client, date="2026-06-20", category="餐饮", note="火锅", amount=200)
        make_bill(client, date="2026-07-05", type="收入", category="工资", note="月薪", amount=10000)

    def test_filter_by_date_range(self, client):
        self._seed(client)
        r = client.get("/api/bills", params={"start": "2026-07-01", "end": "2026-07-31"}).json()
        assert r["total"] == 3

    def test_filter_by_type_category(self, client):
        self._seed(client)
        assert client.get("/api/bills", params={"type": "收入"}).json()["total"] == 1
        assert client.get("/api/bills", params={"category": "餐饮"}).json()["total"] == 2

    def test_keyword(self, client):
        self._seed(client)
        r = client.get("/api/bills", params={"keyword": "火锅"}).json()
        assert r["total"] == 1
        assert r["items"][0]["note"] == "火锅"

    def test_pagination_and_order(self, client):
        self._seed(client)
        r = client.get("/api/bills", params={"page": 1, "page_size": 2}).json()
        assert r["total"] == 4 and len(r["items"]) == 2
        # 按日期倒序
        assert r["items"][0]["date"] >= r["items"][1]["date"]
        r2 = client.get("/api/bills", params={"page": 3, "page_size": 2}).json()
        assert len(r2["items"]) == 0


# ---------- 分类 ----------

class TestCategories:
    def test_builtin_seeded(self, client):
        names = [c["name"] for c in client.get("/api/categories").json()]
        assert names == ["餐饮", "交通", "购物", "娱乐", "工资", "其他"]

    def test_create_duplicate(self, client):
        assert client.post("/api/categories", json={"name": "宠物"}).status_code == 201
        assert client.post("/api/categories", json={"name": "宠物"}).status_code == 400

    def test_rename_syncs_bills(self, client):
        cat = client.post("/api/categories", json={"name": "宠物", "icon": "🐱"}).json()
        make_bill(client, category="宠物")
        r = client.put(f"/api/categories/{cat['id']}", json={"name": "萌宠"})
        assert r.status_code == 200
        bills = client.get("/api/bills").json()["items"]
        assert bills[0]["category"] == "萌宠"  # 历史账单同步改名

    def test_delete_rules(self, client):
        # 内置 → 停用
        builtin = client.get("/api/categories").json()[0]
        assert client.delete(f"/api/categories/{builtin['id']}").json()["result"] == "deactivated"
        # 未引用的自定义 → 硬删除
        cat = client.post("/api/categories", json={"name": "闲置"}).json()
        assert client.delete(f"/api/categories/{cat['id']}").json()["result"] == "deleted"
        # 被引用的自定义 → 停用
        cat2 = client.post("/api/categories", json={"name": "宠物"}).json()
        make_bill(client, category="宠物")
        assert client.delete(f"/api/categories/{cat2['id']}").json()["result"] == "deactivated"

    def test_inactive_category_rejected(self, client):
        cat = client.post("/api/categories", json={"name": "宠物"}).json()
        make_bill(client, category="宠物")
        client.delete(f"/api/categories/{cat['id']}")  # 停用
        r = client.post("/api/bills", json={
            "date": "2026-07-10", "type": "支出", "amount": 5,
            "category": "宠物", "note": "",
        })
        assert r.status_code == 400


# ---------- 预算 ----------

class TestBudgets:
    def test_upsert_and_overview(self, client):
        make_bill(client, date="2026-07-02", category="餐饮", amount=600)
        client.post("/api/budgets", json={"month": "2026-07", "category": None, "amount": 2000})
        client.post("/api/budgets", json={"month": "2026-07", "category": "餐饮", "amount": 500})
        r = client.get("/api/budgets", params={"month": "2026-07"}).json()
        assert r["total_budget"] == 2000
        assert r["total_spent"] == 600
        assert r["total_ratio"] == 30.0
        item = r["items"][0]
        assert item["category"] == "餐饮" and item["spent"] == 600 and item["ratio"] == 120.0

    def test_zero_amount_deletes(self, client):
        client.post("/api/budgets", json={"month": "2026-07", "category": None, "amount": 2000})
        client.post("/api/budgets", json={"month": "2026-07", "category": None, "amount": 0})
        assert client.get("/api/budgets", params={"month": "2026-07"}).json()["total_budget"] is None


# ---------- 统计 / 报表 ----------

class TestReports:
    def test_statistics(self, client):
        make_bill(client, date="2026-07-01", type="收入", category="工资", amount=1000)
        make_bill(client, date="2026-07-02", amount=100.25)
        s = client.get("/api/statistics").json()
        assert s["total_income"] == 1000
        assert s["total_expense"] == 100.25
        assert s["balance"] == 899.75

    def test_monthly_report(self, client):
        make_bill(client, date="2026-06-15", amount=100)   # 上月
        make_bill(client, date="2026-07-01", amount=150, category="餐饮")
        make_bill(client, date="2026-07-02", amount=50, category="交通")
        make_bill(client, date="2026-07-03", type="收入", category="工资", amount=1000)
        r = client.get("/api/reports/monthly", params={"month": "2026-07"}).json()
        assert r["expense"] == 200 and r["income"] == 1000 and r["balance"] == 800
        assert r["prev_expense"] == 100 and r["mom_pct"] == 100.0
        assert r["top_category"]["category"] == "餐饮"
        assert len(r["daily_trend"]) == 31  # 7 月 31 天补全
        assert len(r["large_expenses"]) == 2


# ---------- CSV ----------

class TestCsv:
    def test_export_import_roundtrip(self, client):
        make_bill(client, date="2026-07-01", amount=12.34, note="A")
        make_bill(client, date="2026-07-02", amount=56.78, note="B")
        csv_text = client.get("/api/export/csv").text
        assert "12.34" in csv_text and "56.78" in csv_text

        # 原样导入 → 全部判重跳过
        r = client.post("/api/import/csv", files={"file": ("bills.csv", csv_text.encode("utf-8"))})
        assert r.json() == {"imported": 0, "skipped": 2, "errors": []}

    def test_import_with_errors(self, client):
        content = (
            "日期,类型,金额,分类,备注\n"
            "2026-07-01,支出,10,餐饮,ok\n"
            "bad,支出,10,餐饮,坏日期\n"
            "2026-07-01,支出,-5,餐饮,负金额\n"
            "2026-07-01,支出,10,未知,坏分类\n"
        )
        r = client.post("/api/import/csv", files={"file": ("x.csv", content.encode("utf-8"))}).json()
        assert r["imported"] == 1
        assert len(r["errors"]) == 3

    def test_import_bad_header(self, client):
        r = client.post("/api/import/csv", files={"file": ("x.csv", "a,b,c\n1,2,3".encode("utf-8"))})
        assert r.status_code == 400

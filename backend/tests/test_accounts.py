"""三期测试：账户 / 转账 / 周期账单 / CSV 账户列"""
import io
from datetime import date as _realdate
from unittest import mock

from conftest import make_bill
from app import crud as crud_mod


class FakeDate(_realdate):
    """七期测试：固定今天为 2026-07-28，使账单周期/距还款日断言可确定"""
    @classmethod
    def today(cls):
        return _realdate(2026, 7, 28)


def make_account(client, name="测试卡", type="储蓄卡", opening_balance=1000.0, **kw):
    resp = client.post(
        "/api/accounts",
        json={"name": name, "type": type, "opening_balance": opening_balance, **kw},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def get_balance(client, account_id):
    accounts = client.get("/api/accounts?include_inactive=true").json()
    return next(a["balance"] for a in accounts if a["id"] == account_id)


# ---------- 账户 ----------

class TestAccounts:
    def test_default_account_exists(self, client):
        names = [a["name"] for a in client.get("/api/accounts").json()]
        assert "默认账户" in names

    def test_create_and_duplicate(self, client):
        acc = make_account(client, name="招行")
        assert acc["balance"] == 1000.0
        resp = client.post("/api/accounts", json={"name": "招行", "type": "储蓄卡"})
        assert resp.status_code == 400

    def test_balance_changes_with_bills(self, client):
        """新增/编辑/删除账单后余额正确变化"""
        acc = make_account(client, opening_balance=500.0)
        bill = make_bill(client, amount=100.0, account_id=acc["id"])
        assert get_balance(client, acc["id"]) == 400.0

        # 收入
        make_bill(client, type="收入", category="工资", amount=1000.0, account_id=acc["id"])
        assert get_balance(client, acc["id"]) == 1400.0

        # 编辑：支出 100 → 250
        resp = client.put(
            f"/api/bills/{bill['id']}",
            json={"date": "2026-07-10", "type": "支出", "amount": 250.0,
                  "category": "餐饮", "note": "改", "account_id": acc["id"]},
        )
        assert resp.status_code == 200
        assert get_balance(client, acc["id"]) == 1250.0

        # 删除支出
        client.delete(f"/api/bills/{bill['id']}")
        assert get_balance(client, acc["id"]) == 1500.0

    def test_bill_without_account_goes_default(self, client):
        bill = make_bill(client)
        accounts = client.get("/api/accounts").json()
        default = next(a for a in accounts if a["name"] == "默认账户")
        assert bill["account_id"] == default["id"]

    def test_bill_filter_by_account(self, client):
        acc = make_account(client)
        make_bill(client, account_id=acc["id"], note="A卡")
        make_bill(client, note="默认卡")
        page = client.get(f"/api/bills?account_id={acc['id']}").json()
        assert page["total"] == 1
        assert page["items"][0]["note"] == "A卡"

    def test_inactive_account_rejected(self, client):
        acc = make_account(client)
        client.put(f"/api/accounts/{acc['id']}", json={"active": False})
        resp = client.post(
            "/api/bills",
            json={"date": "2026-07-10", "type": "支出", "amount": 10,
                  "category": "餐饮", "account_id": acc["id"]},
        )
        assert resp.status_code == 400

    def test_delete_referenced_account_deactivates(self, client):
        acc = make_account(client)
        make_bill(client, account_id=acc["id"])
        resp = client.delete(f"/api/accounts/{acc['id']}")
        assert resp.json()["result"] == "deactivated"
        # 未被引用的账户直接删除
        acc2 = make_account(client, name="空账户")
        assert client.delete(f"/api/accounts/{acc2['id']}").json()["result"] == "deleted"


# ---------- 转账 ----------

class TestTransfers:
    def test_transfer_moves_balance_only(self, client):
        """转账只影响两侧余额，不进入收支统计"""
        a = make_account(client, name="A", opening_balance=1000.0)
        b = make_account(client, name="B", opening_balance=0.0)
        stats_before = client.get("/api/statistics").json()

        resp = client.post(
            "/api/transfers",
            json={"date": "2026-07-10", "from_account_id": a["id"],
                  "to_account_id": b["id"], "amount": 300.0, "note": "转账"},
        )
        assert resp.status_code == 201
        assert get_balance(client, a["id"]) == 700.0
        assert get_balance(client, b["id"]) == 300.0

        stats_after = client.get("/api/statistics").json()
        assert stats_after["total_income"] == stats_before["total_income"]
        assert stats_after["total_expense"] == stats_before["total_expense"]
        # 总资产不变（内部转移）
        assert stats_after["total_assets"] == stats_before["total_assets"]

    def test_same_account_rejected(self, client):
        a = make_account(client)
        resp = client.post(
            "/api/transfers",
            json={"date": "2026-07-10", "from_account_id": a["id"],
                  "to_account_id": a["id"], "amount": 10},
        )
        assert resp.status_code == 400

    def test_delete_transfer_restores_balance(self, client):
        a = make_account(client, name="A", opening_balance=500.0)
        b = make_account(client, name="B")
        t = client.post(
            "/api/transfers",
            json={"date": "2026-07-10", "from_account_id": a["id"],
                  "to_account_id": b["id"], "amount": 200.0},
        ).json()
        assert get_balance(client, a["id"]) == 300.0
        client.delete(f"/api/transfers/{t['id']}")
        assert get_balance(client, a["id"]) == 500.0

    def test_query_by_account(self, client):
        a = make_account(client, name="A")
        b = make_account(client, name="B")
        c = make_account(client, name="C")
        client.post("/api/transfers", json={
            "date": "2026-07-10", "from_account_id": a["id"], "to_account_id": b["id"], "amount": 10})
        client.post("/api/transfers", json={
            "date": "2026-07-11", "from_account_id": b["id"], "to_account_id": c["id"], "amount": 20})
        assert len(client.get(f"/api/transfers?account_id={a['id']}").json()) == 1
        assert len(client.get(f"/api/transfers?account_id={b['id']}").json()) == 2


# ---------- 统计（账户维度） ----------

class TestAccountStatistics:
    def test_credit_debt(self, client):
        cc = make_account(client, name="信用卡", type="信用卡", opening_balance=0.0)
        make_bill(client, amount=88.5, account_id=cc["id"])
        stats = client.get("/api/statistics").json()
        assert stats["credit_debt"] == 88.5
        assert any(a["name"] == "信用卡" and a["balance"] == -88.5 for a in stats["accounts"])

    def test_total_assets_is_account_sum(self, client):
        make_account(client, name="A", opening_balance=1000.0)
        make_account(client, name="B", opening_balance=250.5)
        stats = client.get("/api/statistics").json()
        expected = round(sum(a["balance"] for a in stats["accounts"]), 2)
        assert stats["total_assets"] == expected == 1250.5


# ---------- 周期账单 ----------

class TestRecurring:
    def _rule(self, client, **overrides):
        acc = client.get("/api/accounts").json()[0]
        payload = {
            "name": "房租", "type": "支出", "amount": 2500.0, "category": "其他",
            "account_id": acc["id"], "frequency": "每月", "next_date": "2026-07-01",
        }
        payload.update(overrides)
        resp = client.post("/api/recurring-rules", json=payload)
        assert resp.status_code == 201, resp.text
        return resp.json()

    def test_run_due_generates_and_idempotent(self, client):
        """到期生成账单；同一天重复运行不重复生成"""
        self._rule(client)  # next_date=2026-07-01 已过期
        r1 = client.post("/api/recurring-rules/run-due").json()
        assert r1["generated"] == 1
        r2 = client.post("/api/recurring-rules/run-due").json()
        assert r2["generated"] == 0  # 幂等

        bills = client.get("/api/bills?keyword=房租").json()
        assert bills["total"] == 1
        assert bills["items"][0]["note"] == "[周期] 房租"
        assert bills["items"][0]["date"] == "2026-07-01"

    def test_backfill_multiple_periods(self, client):
        """next_date 落后多期时逐期补齐"""
        self._rule(client, frequency="每周", next_date="2026-07-06")
        r = client.post("/api/recurring-rules/run-due").json()
        # 7-06 / 7-13 / 7-20 / 7-27（今天 2026-07-27）
        assert r["generated"] >= 3

    def test_inactive_rule_skipped(self, client):
        rule = self._rule(client)
        client.delete(f"/api/recurring-rules/{rule['id']}")
        r = client.post("/api/recurring-rules/run-due").json()
        assert r["generated"] == 0

    def test_custom_frequency_requires_interval(self, client):
        acc = client.get("/api/accounts").json()[0]
        resp = client.post("/api/recurring-rules", json={
            "name": "X", "type": "支出", "amount": 10, "category": "其他",
            "account_id": acc["id"], "frequency": "自定义", "next_date": "2026-07-01",
        })
        assert resp.status_code == 400

    def test_month_end_clamp(self, client):
        """每月 31 号规则跨到小月时收敛到月末"""
        from datetime import date as _date

        self._rule(client, name="月末", frequency="每月", next_date="2026-05-31")
        client.post("/api/recurring-rules/run-due")
        rules = client.get("/api/recurring-rules").json()
        rule = next(x for x in rules if x["name"] == "月末")
        # next_date 已推进到未来
        assert rule["next_date"] > _date.today().isoformat()
        bills = client.get("/api/bills?keyword=月末").json()
        dates = {b["date"] for b in bills["items"]}
        # 5-31 生成后推进到 6-30（月末收敛），两笔必然存在
        assert {"2026-05-31", "2026-06-30"} <= dates


# ---------- CSV 账户列 ----------

class TestCsvAccounts:
    def test_export_has_account_column(self, client):
        acc = make_account(client, name="出口卡")
        make_bill(client, account_id=acc["id"], note="csv测试")
        text = client.get("/api/export/csv").text.lstrip("\ufeff")
        lines = text.strip().splitlines()
        assert lines[0].strip() == "日期,类型,金额,分类,备注,账户"
        assert "出口卡" in lines[1]

    def test_import_v2_goes_default(self, client):
        """v2 五列 CSV 兼容导入 → 默认账户"""
        csv_body = "\ufeff日期,类型,金额,分类,备注\n2026-07-15,支出,66.60,购物,v2兼容\n"
        resp = client.post(
            "/api/import/csv",
            files={"file": ("v2.csv", io.BytesIO(csv_body.encode("utf-8")), "text/csv")},
        )
        assert resp.json()["imported"] == 1
        bill = client.get("/api/bills?keyword=v2兼容").json()["items"][0]
        default = next(a for a in client.get("/api/accounts").json() if a["name"] == "默认账户")
        assert bill["account_id"] == default["id"]

    def test_import_v3_with_account(self, client):
        acc = make_account(client, name="进口卡")
        csv_body = (
            "\ufeff日期,类型,金额,分类,备注,账户\n"
            f"2026-07-16,支出,10.00,餐饮,v3带账户,进口卡\n"
            "2026-07-16,支出,20.00,餐饮,账户不存在,不存在的卡\n"
        )
        resp = client.post(
            "/api/import/csv",
            files={"file": ("v3.csv", io.BytesIO(csv_body.encode("utf-8")), "text/csv")},
        ).json()
        assert resp["imported"] == 1
        assert len(resp["errors"]) == 1 and "不存在的卡" in resp["errors"][0]
        bill = client.get("/api/bills?keyword=v3带账户").json()["items"][0]
        assert bill["account_id"] == acc["id"]


# ---------- 七期：信用卡账单日/还款日 + 还款视图 ----------

class TestPhase7CreditCard:
    def test_create_with_statement_days(self, client):
        acc = make_account(
            client, name="招行信用卡", type="信用卡", opening_balance=0.0,
            statement_day=5, payment_day=25,
        )
        assert acc["statement_day"] == 5
        assert acc["payment_day"] == 25
        # 持久化：重新拉取仍带字段
        again = next(
            a for a in client.get("/api/accounts?include_inactive=true").json()
            if a["id"] == acc["id"]
        )
        assert again["statement_day"] == 5 and again["payment_day"] == 25

    def test_invalid_day_rejected(self, client):
        r1 = client.post("/api/accounts", json={
            "name": "坏卡1", "type": "信用卡", "statement_day": 0,
        })
        assert r1.status_code == 422
        r2 = client.post("/api/accounts", json={
            "name": "坏卡2", "type": "信用卡", "payment_day": 31,
        })
        assert r2.status_code == 422

    def test_update_statement_days(self, client):
        acc = make_account(client, name="中信卡", type="信用卡")
        assert acc["statement_day"] is None
        resp = client.put(f"/api/accounts/{acc['id']}", json={"statement_day": 15, "payment_day": 3})
        assert resp.status_code == 200
        assert resp.json()["statement_day"] == 15
        assert resp.json()["payment_day"] == 3

    def test_statistics_repayment_view(self, client):
        acc = make_account(
            client, name="招行信用卡", type="信用卡", opening_balance=0.0,
            statement_day=5, payment_day=25,
        )
        default = client.get("/api/accounts").json()[0]  # 默认账户，用于还款转出
        # 本期账单周期内消费：2026-07-03（窗口 06-05 < d <= 07-05）
        make_bill(client, type="支出", category="购物", amount=100.0, account_id=acc["id"], date="2026-07-03")
        # 下个周期消费：2026-07-10（不计入本期应还）
        make_bill(client, type="支出", category="餐饮", amount=50.0, account_id=acc["id"], date="2026-07-10")
        # 本期还款入账：2026-07-20（> 07-05）
        client.post("/api/transfers", json={
            "date": "2026-07-20", "from_account_id": default["id"],
            "to_account_id": acc["id"], "amount": 40.0,
        })
        with mock.patch.object(crud_mod, "date", FakeDate):
            stats = client.get("/api/statistics").json()
        cards = stats["credit_cards"]
        assert len(cards) == 1
        c = cards[0]
        # 负债 = 总消费 150 - 本期还款 40 = 110（07-10 的 50 属下一账单周期）
        assert c["debt"] == 110.0
        assert c["due_amount"] == 100.0
        assert c["paid_amount"] == 40.0
        assert c["remaining"] == 60.0
        # 八期：账单日 5 号 → 还款日当月 25 号；today=07-28 已过 07-25 → 逾期 3 天
        assert c["status"] == "overdue"
        assert c["overdue_days"] == 3
        assert c["due_date"] == "2026-07-25"
        assert c["days_to_payment"] is None

    def test_no_statement_day_falls_back_to_debt(self, client):
        acc = make_account(client, name="无账单日卡", type="信用卡", opening_balance=0.0)
        make_bill(client, type="支出", category="购物", amount=200.0, account_id=acc["id"], date="2026-07-10")
        with mock.patch.object(crud_mod, "date", FakeDate):
            cards = client.get("/api/statistics").json()["credit_cards"]
        assert len(cards) == 1
        # 未设账单日：本月应还回退为当前总欠款，已还 0
        assert cards[0]["due_amount"] == 200.0
        assert cards[0]["paid_amount"] == 0.0
        assert cards[0]["remaining"] == 200.0
        assert cards[0]["days_to_payment"] is None


# ---------- 八期：信用卡状态语义（逾期/未到期/到期日/清空/类型切换） ----------

class TestPhase8CreditCardStatus:
    def test_overdue_not_future_payment_day(self, client):
        """逾期应显示 overdue + overdue_days，而非跳到下个未来还款日"""
        acc = make_account(client, name="逾期卡", type="信用卡", opening_balance=0.0,
                           statement_day=5, payment_day=20)
        default = client.get("/api/accounts").json()[0]
        # 上一账单周期消费 (06-05, 07-05]：计入本期应还
        make_bill(client, type="支出", category="购物", amount=300.0, account_id=acc["id"], date="2026-06-20")
        # 不还款 → 逾期（账单日 5 → 还款日当月 20 号，today 07-28 已过 07-20）
        with mock.patch.object(crud_mod, "date", FakeDate):
            cards = client.get("/api/statistics").json()["credit_cards"]
        c = cards[0]
        assert c["status"] == "overdue"
        assert c["overdue_days"] == 8          # 2026-07-28 - 2026-07-20
        assert c["due_date"] == "2026-07-20"
        assert c["days_to_payment"] is None
        assert c["remaining"] == 300.0

    def test_not_due_shows_days(self, client):
        """未到期（还款日在下月）显示距还款日天数"""
        acc = make_account(client, name="未到期卡", type="信用卡", opening_balance=0.0,
                           statement_day=25, payment_day=10)
        make_bill(client, type="支出", category="购物", amount=100.0, account_id=acc["id"], date="2026-07-10")
        with mock.patch.object(crud_mod, "date", FakeDate):
            cards = client.get("/api/statistics").json()["credit_cards"]
        c = cards[0]
        # 账单日 25 → 还款日 10 号（下月 08-10）
        assert c["status"] == "not_due"
        assert c["days_to_payment"] == 13     # 07-28 -> 08-10
        assert c["due_date"] == "2026-08-10"
        assert c["overdue_days"] is None

    def test_due_today_shows_zero(self, client):
        """还款日恰为今天 → due_today，距还款日 0 天"""
        acc = make_account(client, name="到期卡", type="信用卡", opening_balance=0.0,
                           statement_day=5, payment_day=28)
        make_bill(client, type="支出", category="购物", amount=100.0, account_id=acc["id"], date="2026-07-03")
        with mock.patch.object(crud_mod, "date", FakeDate):
            cards = client.get("/api/statistics").json()["credit_cards"]
        c = cards[0]
        # 账单日 5 → 还款日 28 号（当月 07-28 = today）
        assert c["status"] == "due_today"
        assert c["days_to_payment"] == 0
        assert c["due_date"] == "2026-07-28"

    def test_clear_statement_fields(self, client):
        """更新时显式传 null 清空账单日/还款日（需 exclude_unset 支持）"""
        acc = make_account(client, name="清空卡", type="信用卡",
                           statement_day=10, payment_day=15)
        assert acc["statement_day"] == 10
        resp = client.put(f"/api/accounts/{acc['id']}",
                          json={"statement_day": None, "payment_day": None})
        assert resp.status_code == 200
        body = resp.json()
        assert body["statement_day"] is None
        assert body["payment_day"] is None
        with mock.patch.object(crud_mod, "date", FakeDate):
            cards = client.get("/api/statistics").json()["credit_cards"]
        assert cards[0]["status"] == "unconfigured"
        assert cards[0]["due_date"] is None

    def test_switch_credit_to_savings_clears(self, client):
        """信用卡改成储蓄卡，账单日/还款日自动清空"""
        acc = make_account(client, name="转储蓄卡", type="信用卡",
                           statement_day=8, payment_day=18)
        resp = client.put(f"/api/accounts/{acc['id']}", json={"type": "储蓄卡"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["type"] == "储蓄卡"
        assert body["statement_day"] is None
        assert body["payment_day"] is None

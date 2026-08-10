"""九期测试：Sync Package v1 导出/导入/合并"""
import json
import os
import tempfile
import uuid as uuid_lib
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

os.environ["FINANCE_DB"] = tempfile.NamedTemporaryFile(delete=False, suffix=".db").name

from app.database import ensure_latest_database
from app.database import SessionLocal
from app.main import app
from app import models, schemas

ensure_latest_database()


@pytest.fixture(scope="function")
def db():
    """每个函数独立 session，事务回滚"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function")
def client():
    return TestClient(app)


def _seed(db):
    """播种测试数据"""
    from app import crud
    crud.ensure_builtin_categories(db)
    crud.ensure_default_account(db)
    acc = db.query(models.Account).first()
    return acc


class TestPhase9Sync:
    def test_sync_export_shape(self, client):
        """导出包含全部字段和版本号"""
        resp = client.get("/api/sync/export")
        assert resp.status_code == 200
        pkg = resp.json()
        assert pkg["version"] == 2
        assert "exported_at" in pkg
        assert "device_id" in pkg
        for key in ("accounts", "bills", "transfers", "recurring_rules", "templates", "categories"):
            assert key in pkg, f"缺少 {key}"
            assert isinstance(pkg[key], list)

    def test_sync_export_account_has_uuid(self, client, db):
        """导出的账户包含 uuid/created_at/updated_at"""
        # 创建测试账户
        acc = models.Account(
            name=f"sync-test-{uuid_lib.uuid4().hex[:6]}",
            type="储蓄卡",
            opening_balance=100,
            sort=1,
            active=True,
        )
        db.add(acc)
        db.commit()
        resp = client.get("/api/sync/export")
        pkg = resp.json()
        accounts = [a for a in pkg["accounts"] if a.get("uuid") == acc.uuid]
        assert len(accounts) == 1
        a = accounts[0]
        assert a["uuid"] == acc.uuid
        assert a["created_at"] is not None
        assert a["updated_at"] is not None

    def test_sync_import_new_records(self, client, db):
        """导入新记录应成功插入"""
        uid = str(uuid_lib.uuid4())
        pkg = {
            "version": 1,
            "exported_at": "2026-07-28T10:00:00",
            "device_id": "test",
            "accounts": [{
                "uuid": uid,
                "name": f"imported-{uid[:6]}",
                "type": "储蓄卡",
                "opening_balance": 200,
                "sort": 0,
                "active": True,
                "statement_day": None,
                "payment_day": None,
                "created_at": "2026-07-28T10:00:00",
                "updated_at": "2026-07-28T10:00:00",
                "deleted_at": None,
                "id": 99999,
            }],
            "bills": [],
            "transfers": [],
            "recurring_rules": [],
            "templates": [],
            "categories": [],
        }
        resp = client.post("/api/sync/import", json=pkg)
        assert resp.status_code == 200
        result = resp.json()
        assert result["imported"] >= 1
        # 验证 uuid 已入库
        record = db.query(models.Account).filter(models.Account.uuid == uid).first()
        assert record is not None
        assert record.name.startswith("imported-")

    def test_sync_import_update_existing(self, client, db):
        """导入已有 uuid 的记录，updated_at 较新应更新"""
        uid = str(uuid_lib.uuid4())
        acc = models.Account(
            name=f"original-{uid[:6]}",
            type="储蓄卡",
            opening_balance=100,
            sort=0,
            active=True,
            uuid=uid,
            created_at=datetime(2026, 7, 27, 10, 0, 0),
            updated_at=datetime(2026, 7, 27, 10, 0, 0),
            deleted_at=None,
        )
        db.add(acc)
        db.commit()
        old_id = acc.id
        # 导入较新数据
        pkg = {
            "version": 1,
            "exported_at": "2026-07-28T12:00:00",
            "device_id": "test",
            "accounts": [{
                "uuid": uid,
                "name": f"updated-{uid[:6]}",
                "type": "储蓄卡",
                "opening_balance": 300,
                "sort": 1,
                "active": True,
                "statement_day": None,
                "payment_day": None,
                "created_at": "2026-07-27T10:00:00",
                "updated_at": "2026-07-28T12:00:00",
                "deleted_at": None,
                "id": 99998,
            }],
            "bills": [],
            "transfers": [],
            "recurring_rules": [],
            "templates": [],
            "categories": [],
        }
        resp = client.post("/api/sync/import", json=pkg)
        assert resp.status_code == 200
        result = resp.json()
        assert result["updated"] >= 1
        # 验证已更新（名称和余额改变）
        db.expire_all()
        record = db.query(models.Account).filter(models.Account.uuid == uid).first()
        assert record is not None
        assert record.id == old_id  # id 不变
        assert record.name.startswith("updated-")
        assert record.opening_balance == 300

    def test_sync_v2_bill_template_uuid_rewrites_to_local_template(self, db):
        """v2 账单按 template_uuid 绑定本地模板，不信任远端数字 template_id"""
        from app.sync import import_package

        account = models.Account(
            name=f"v2-account-{uuid_lib.uuid4().hex[:6]}",
            type="\u50a8\u84c4\u5361",
            opening_balance=0,
            sort=0,
            active=True,
        )
        db.add(account)
        db.flush()
        template = models.BillTemplate(
            name=f"v2-template-{uuid_lib.uuid4().hex[:6]}",
            type="\u652f\u51fa",
            amount=25,
            category="\u9910\u996e",
            account_id=account.id,
            note="template",
            sort=0,
            active=True,
        )
        db.add(template)
        db.commit()

        bill_uuid = str(uuid_lib.uuid4())
        pkg = {
            "version": 2,
            "exported_at": "2026-07-28T10:00:00",
            "device_id": "test",
            "accounts": [],
            "templates": [],
            "bills": [{
                "uuid": bill_uuid,
                "date": "2026-07-28",
                "type": "\u652f\u51fa",
                "amount": 25,
                "category": "\u9910\u996e",
                "note": "from-template",
                "account_id": 999999,
                "account_uuid": account.uuid,
                "reviewed": True,
                "source": "template",
                "template_id": 999999,
                "template_uuid": template.uuid,
                "created_at": "2026-07-28T10:00:00",
                "updated_at": "2026-07-28T10:00:00",
                "deleted_at": None,
            }],
            "transfers": [],
            "recurring_rules": [],
            "categories": [],
        }

        result = import_package(db, pkg)
        assert result["imported"] == 1
        assert result["skipped"] == 0
        record = db.query(models.Bill).filter(models.Bill.uuid == bill_uuid).first()
        assert record is not None
        assert record.account_id == account.id
        assert record.template_id == template.id

    def test_sync_v2_unresolved_account_or_template_uuid_skips_bill(self, db):
        """v2 账单外键 uuid 无法解析时跳过整条，避免写入远端旧数字 id"""
        from app.sync import import_package

        account = models.Account(
            name=f"v2-skip-account-{uuid_lib.uuid4().hex[:6]}",
            type="\u50a8\u84c4\u5361",
            opening_balance=0,
            sort=0,
            active=True,
        )
        db.add(account)
        db.flush()
        template = models.BillTemplate(
            name=f"v2-skip-template-{uuid_lib.uuid4().hex[:6]}",
            type="\u652f\u51fa",
            amount=30,
            category="\u9910\u996e",
            account_id=account.id,
            note="template",
            sort=0,
            active=True,
        )
        db.add(template)
        db.commit()

        missing_account_bill_uuid = str(uuid_lib.uuid4())
        missing_template_bill_uuid = str(uuid_lib.uuid4())
        base_bill = {
            "date": "2026-07-28",
            "type": "\u652f\u51fa",
            "amount": 30,
            "category": "\u9910\u996e",
            "note": "skip",
            "reviewed": True,
            "source": "template",
            "created_at": "2026-07-28T10:00:00",
            "updated_at": "2026-07-28T10:00:00",
            "deleted_at": None,
        }
        pkg = {
            "version": 2,
            "exported_at": "2026-07-28T10:00:00",
            "device_id": "test",
            "accounts": [],
            "templates": [],
            "bills": [
                {
                    **base_bill,
                    "uuid": missing_account_bill_uuid,
                    "account_id": account.id,
                    "account_uuid": "missing-account-uuid",
                    "template_id": template.id,
                    "template_uuid": template.uuid,
                },
                {
                    **base_bill,
                    "uuid": missing_template_bill_uuid,
                    "account_id": account.id,
                    "account_uuid": account.uuid,
                    "template_id": template.id,
                    "template_uuid": "missing-template-uuid",
                },
            ],
            "transfers": [],
            "recurring_rules": [],
            "categories": [],
        }

        result = import_package(db, pkg)
        assert result["skipped"] == 2
        assert db.query(models.Bill).filter(
            models.Bill.uuid.in_([missing_account_bill_uuid, missing_template_bill_uuid])
        ).count() == 0

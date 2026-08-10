"""pytest 夹具：每个测试会话使用独立临时数据库"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

# 测试库指向临时文件，必须在导入 app 之前设置
_tmp = Path(tempfile.mkdtemp()) / "test_finance.db"
os.environ["FINANCE_DB"] = str(_tmp)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.database import Base, engine, SessionLocal  # noqa: E402
from app import crud  # noqa: E402


@pytest.fixture()
def client():
    """每个测试用干净的库（重建所有表 + 内置分类 + 默认账户）"""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        crud.ensure_builtin_categories(db)
        crud.ensure_default_account(db)
    with TestClient(app) as c:
        yield c


def make_bill(client, **overrides):
    payload = {
        "date": "2026-07-10",
        "type": "支出",
        "amount": 50.5,
        "category": "餐饮",
        "note": "测试",
    }
    payload.update(overrides)
    resp = client.post("/api/bills", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()

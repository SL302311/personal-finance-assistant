"""一期 → 二期 数据库迁移脚本

变更内容：
    1. bills.amount 由 float 元 → 整数分
    2. 新建 categories / budgets 表，写入内置分类
    3. 新建索引 ix_bills_date_type / ix_bills_category
    4. PRAGMA user_version = 2（幂等标记）

用法（在 personal-finance 目录下）：
    python database/migrate_v2.py
迁移前自动备份为 finance.backup-v1.db
"""
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database import DB_PATH, engine, Base, SessionLocal  # noqa: E402
from app import crud  # noqa: E402


def migrate() -> None:
    if not DB_PATH.exists():
        print("[skip] 数据库不存在，直接运行 init_db.py 即可")
        return

    conn = sqlite3.connect(DB_PATH)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version >= 2:
            print("[skip] 已是 v2，无需迁移")
            return

        backup = DB_PATH.with_name("finance.backup-v1.db")
        shutil.copy2(DB_PATH, backup)
        print(f"[ok] 已备份 -> {backup}")

        # 1. 金额 元 → 分
        conn.execute("UPDATE bills SET amount = CAST(ROUND(amount * 100) AS INTEGER)")
        # 2. 索引
        conn.execute("CREATE INDEX IF NOT EXISTS ix_bills_date_type ON bills (date, type)")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_bills_category ON bills (category)")
        conn.execute("PRAGMA user_version = 2")
        conn.commit()
        print("[ok] bills.amount 已转为整数分，索引已建立")
    finally:
        conn.close()

    # 3. 新表 + 内置分类（用 SQLAlchemy 建，保证结构一致）
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        crud.ensure_builtin_categories(db)
    print("[ok] categories / budgets 表就绪，内置分类已写入")
    print("[done] 迁移完成")


if __name__ == "__main__":
    migrate()

"""三期 → 四期 数据库迁移脚本

变更内容：
    1. 新建 bill_templates / auto_rules / operation_logs 三张表
    2. bills 增加 reviewed / source / template_id 三列
       - 历史账单：reviewed=1、source='manual'、template_id=NULL
    3. PRAGMA user_version = 4（幂等标记）

用法（在 personal-finance 目录下）：
    python database/migrate_v4.py
迁移前自动备份为 finance.backup-v3.db
"""
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database import DB_PATH, engine, Base, SessionLocal  # noqa: E402


def migrate() -> None:
    if not DB_PATH.exists():
        print("[skip] 数据库不存在，直接运行 init_db.py --reset --seed 即可")
        return

    conn = sqlite3.connect(DB_PATH)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version >= 4:
            print("[skip] 已是 v4，无需迁移")
            return
        if version < 3:
            print("[error] 请先运行 migrate_v3.py 升级到 v3")
            return

        backup = DB_PATH.with_name("finance.backup-v3.db")
        shutil.copy2(DB_PATH, backup)
        print(f"[ok] 已备份 -> {backup}")
    finally:
        conn.close()

    # 1. 新表（bill_templates / auto_rules / operation_logs）
    Base.metadata.create_all(bind=engine)
    print("[ok] 新建 bill_templates / auto_rules / operation_logs 表")

    # 2. bills 扩展列
    conn = sqlite3.connect(DB_PATH)
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(bills)").fetchall()]
        if "reviewed" not in cols:
            conn.execute("ALTER TABLE bills ADD COLUMN reviewed INTEGER NOT NULL DEFAULT 1")
            print("[ok] bills.reviewed 列已新增")
        if "source" not in cols:
            conn.execute("ALTER TABLE bills ADD COLUMN source VARCHAR(12) NOT NULL DEFAULT 'manual'")
            print("[ok] bills.source 列已新增")
        if "template_id" not in cols:
            conn.execute("ALTER TABLE bills ADD COLUMN template_id INTEGER REFERENCES bill_templates(id)")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_bills_template_id ON bills (template_id)")
            print("[ok] bills.template_id 列已新增")

        # 历史账单：已对账、来源手动
        conn.execute("UPDATE bills SET reviewed = 1, source = 'manual' WHERE reviewed IS NULL OR source IS NULL")
        conn.execute("PRAGMA user_version = 4")
        conn.commit()
        n = conn.execute("SELECT COUNT(*) FROM bills").fetchone()[0]
        print(f"[ok] {n} 条历史账单标记 reviewed=1 / source='manual'")
    finally:
        conn.close()

    print("[done] v4 迁移完成")


if __name__ == "__main__":
    migrate()

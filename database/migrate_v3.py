"""二期 → 三期 数据库迁移脚本

变更内容：
    1. 新建 accounts / transfers / recurring_rules 表
    2. 新建「默认账户」，bills 增加 account_id 列并全部挂到默认账户
    3. PRAGMA user_version = 3（幂等标记）

用法（在 personal-finance 目录下）：
    python database/migrate_v3.py
迁移前自动备份为 finance.backup-v2.db

余额口径：账户余额 = 初始余额 + 收入 - 支出 + 转入 - 转出（实时计算）。
迁移不改动任何金额数据，历史统计结果保持不变。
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
        if version >= 3:
            print("[skip] 已是 v3，无需迁移")
            return
        if version < 2:
            print("[error] 请先运行 migrate_v2.py 升级到 v2")
            return

        backup = DB_PATH.with_name("finance.backup-v2.db")
        shutil.copy2(DB_PATH, backup)
        print(f"[ok] 已备份 -> {backup}")
    finally:
        conn.close()

    # 1. 新表（accounts / transfers / recurring_rules）
    Base.metadata.create_all(bind=engine)

    # 2. 默认账户 + bills.account_id 列
    with SessionLocal() as db:
        default = crud.ensure_default_account(db)
        default_id = default.id
    print(f"[ok] 默认账户就绪 (id={default_id})")

    conn = sqlite3.connect(DB_PATH)
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(bills)").fetchall()]
        if "account_id" not in cols:
            conn.execute("ALTER TABLE bills ADD COLUMN account_id INTEGER REFERENCES accounts(id)")
            print("[ok] bills.account_id 列已新增")
        conn.execute(
            "UPDATE bills SET account_id = ? WHERE account_id IS NULL", (default_id,)
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_bills_account_id ON bills (account_id)"
        )
        conn.execute("PRAGMA user_version = 3")
        conn.commit()
        n = conn.execute(
            "SELECT COUNT(*) FROM bills WHERE account_id = ?", (default_id,)
        ).fetchone()[0]
        print(f"[ok] {n} 条历史账单已挂到默认账户")
    finally:
        conn.close()

    print("[done] v3 迁移完成")


if __name__ == "__main__":
    migrate()

"""数据库连接配置：SQLite + SQLAlchemy

数据目录优先级（五期）：
    FINANCE_DB        完整的数据库文件路径（测试 / 显式指定）
    DESKTOP_DATA_DIR  用户数据目录，库文件为该目录下的 finance.db
    APPDATA           Windows：%APPDATA%/PersonalFinance/finance.db
    （均未设置）       回退到项目根目录 database/finance.db（开发态）

提供 ensure_latest_database()：首次启动自动建库并迁移到最新结构（v6）。
"""
import datetime
import os
import shutil
import sqlite3
import uuid as uuid_lib
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def _user_data_dir() -> Path:
    """解析用户数据目录（桌面态落在 %APPDATA%/PersonalFinance，避免安装目录不可写）"""
    if os.environ.get("DESKTOP_DATA_DIR"):
        d = Path(os.environ["DESKTOP_DATA_DIR"])
    elif os.environ.get("APPDATA"):
        d = Path(os.environ["APPDATA"]) / "PersonalFinance"
    elif os.environ.get("FINANCE_DB"):
        d = Path(os.environ["FINANCE_DB"]).resolve().parent
    else:
        d = Path(__file__).resolve().parents[2] / "database"
    d.mkdir(parents=True, exist_ok=True)
    return d


# 数据库文件统一放在用户数据目录（或环境变量指定），避免安装目录不可写
if os.environ.get("FINANCE_DB"):
    DB_PATH = Path(os.environ["FINANCE_DB"]).resolve()
else:
    DB_PATH = _user_data_dir() / "finance.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},  # SQLite 多线程访问
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI 依赖注入：每个请求一个独立 Session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def user_data_dir() -> Path:
    """用户数据目录（账本 / 日志 / 备份都放这里）"""
    return _user_data_dir()


def log_dir() -> Path:
    d = _user_data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def backup_dir() -> Path:
    d = _user_data_dir() / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sqlite_checkpoint() -> None:
    """把 WAL 内容合并回主库文件，确保拷贝出的备份是最新完整数据"""
    try:
        conn = sqlite3.connect(str(DB_PATH))
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()
    except Exception:
        pass


def _is_sqlite_file(p: Path) -> bool:
    try:
        conn = sqlite3.connect(str(p))
        try:
            conn.execute("SELECT name FROM sqlite_master LIMIT 1")
            return True
        finally:
            conn.close()
    except Exception:
        return False


def backup_database(tag: str | None = None) -> Path:
    """对当前账本做一次时间点备份，返回备份文件路径"""
    _sqlite_checkpoint()
    # 关闭当前会话并丢弃连接池，确保拷贝时不会读写冲突
    try:
        SessionLocal().close()
    except Exception:
        pass
    engine.dispose()
    backup_dir().mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"finance-{ts}.db" if not tag else f"finance-{tag}-{ts}.db"
    dst = backup_dir() / name
    shutil.copyfile(DB_PATH, dst)
    return dst


def list_backups() -> list[dict]:
    d = backup_dir()
    out: list[dict] = []
    for f in sorted(d.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
        out.append(
            {
                "name": f.name,
                "size": f.stat().st_size,
                "mtime": int(f.stat().st_mtime),
            }
        )
    return out


def restore_database_from_file(src: Path) -> None:
    """用上传/选择的 .db 文件替换当前账本（会先自动备份当前库）"""
    if not _is_sqlite_file(src):
        raise ValueError("不是有效的 SQLite 数据库文件")
    # 自动备份当前库，便于出错回退
    backup_database(tag="pre-restore")
    # 丢弃旧连接池，替换文件内容；引擎对象不变，下次会话会自动重连到新文件
    try:
        SessionLocal().close()
    except Exception:
        pass
    engine.dispose()
    shutil.copyfile(src, DB_PATH)
    # 对新库执行结构校验/迁移，保证内置分类与默认账户存在
    ensure_latest_database()


def _ensure_columns() -> None:
    """为已存在但未到 v4 结构的旧库补齐缺失列（幂等）"""
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "bills" in tables:
            cols = {r[1] for r in cur.execute("PRAGMA table_info(bills)").fetchall()}
            for col, ddl in (
                ("reviewed", "BOOLEAN NOT NULL DEFAULT 1"),
                ("source", "VARCHAR(12) NOT NULL DEFAULT 'manual'"),
                ("template_id", "INTEGER"),
            ):
                if col not in cols:
                    cur.execute(f"ALTER TABLE bills ADD COLUMN {col} {ddl}")
        if "auto_rules" in tables:
            acols = {r[1] for r in cur.execute("PRAGMA table_info(auto_rules)").fetchall()}
            if "match_mode" not in acols:
                cur.execute(
                    "ALTER TABLE auto_rules ADD COLUMN match_mode VARCHAR(12) NOT NULL DEFAULT 'contains'"
                )
        if "accounts" in tables:
            accols = {r[1] for r in cur.execute("PRAGMA table_info(accounts)").fetchall()}
            for col in ("statement_day", "payment_day"):
                if col not in accols:
                    cur.execute(f"ALTER TABLE accounts ADD COLUMN {col} INTEGER")
        conn.commit()
    finally:
        conn.close()


def ensure_latest_database() -> None:
    """启动时确保数据库结构为最新（v6）：
    - 新库：直接建全部表
    - 旧库：补齐缺失列并升级 user_version
    - 始终确保内置分类与默认账户存在
    """
    from . import crud  # 延迟导入，避免循环依赖

    Base.metadata.create_all(bind=engine)
    _ensure_columns()
    _ensure_sync_columns()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA user_version = 6")
    with SessionLocal() as db:
        crud.ensure_builtin_categories(db)
        crud.ensure_default_account(db)


_SYNC_TABLES = ["bills", "accounts", "transfers", "recurring_rules", "bill_templates", "categories"]
"""九期+十期：需要补齐 uuid / created_at / updated_at / deleted_at 的表"""


def _ensure_sync_columns() -> None:
    """为旧库补齐九期同步字段（uuid/created_at/updated_at/deleted_at），幂等。"""
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        for tbl in _SYNC_TABLES:
            if tbl not in tables:
                continue
            cols = {r[1] for r in cur.execute(f"PRAGMA table_info({tbl})").fetchall()}
            alterations: list[str] = []
            if "uuid" not in cols:
                alterations.append("ALTER TABLE {} ADD COLUMN uuid VARCHAR(36)".format(tbl))
            if "created_at" not in cols:
                alterations.append("ALTER TABLE {} ADD COLUMN created_at TIMESTAMP".format(tbl))
            if "updated_at" not in cols:
                alterations.append("ALTER TABLE {} ADD COLUMN updated_at TIMESTAMP".format(tbl))
            if "deleted_at" not in cols:
                alterations.append("ALTER TABLE {} ADD COLUMN deleted_at TIMESTAMP".format(tbl))
            if alterations:
                for ddl in alterations:
                    cur.execute(ddl)
                # 补齐已有行的 uuid 与时间戳
                now = datetime.datetime.now().isoformat()
                if "uuid" not in cols:
                    rows = cur.execute(f"SELECT id FROM {tbl} WHERE uuid IS NULL").fetchall()
                    for (rid,) in rows:
                        uid = str(uuid_lib.uuid4())
                        cur.execute(f"UPDATE {tbl} SET uuid=?, created_at=?, updated_at=? WHERE id=?", (uid, now, now, rid))
                else:
                    cur.execute(f"UPDATE {tbl} SET created_at=COALESCE(created_at, ?), updated_at=COALESCE(updated_at, ?) WHERE created_at IS NULL", (now, now))
        # 为 uuid 列建唯一索引（方便同步按 uuid 合并）
        for tbl in _SYNC_TABLES:
            if tbl in tables:
                cur.execute(
                    f"CREATE UNIQUE INDEX IF NOT EXISTS ix_{tbl}_uuid ON {tbl}(uuid) WHERE uuid IS NOT NULL"
                )
        conn.commit()
    finally:
        conn.close()

"""数据库初始化脚本

用法（在 personal-finance 目录下执行）：
    python database/init_db.py            # 建表
    python database/init_db.py --seed     # 建表并写入示例数据
    python database/init_db.py --reset    # 删除旧库后重建（可与 --seed 连用）
"""
import sys
from datetime import date, timedelta
from pathlib import Path
from random import choice, randint, uniform

# 让脚本可以导入 backend/app 包
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database import Base, engine, SessionLocal, DB_PATH  # noqa: E402
from app.models import (  # noqa: E402
    Account,
    AutoRule,
    Bill,
    BillTemplate,
    Budget,
    RecurringRule,
    Transfer,
)
from app import crud  # noqa: E402


def create_tables(reset: bool = False) -> None:
    if reset and DB_PATH.exists():
        engine.dispose()
        DB_PATH.unlink()
        print(f"[reset] 已删除旧数据库 {DB_PATH}")
    Base.metadata.create_all(bind=engine)
    # 标记为 v4 结构（金额整数分 + 账户体系 + 模板/规则/日志）
    import sqlite3

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA user_version = 4")
    with SessionLocal() as db:
        crud.ensure_builtin_categories(db)
        crud.ensure_default_account(db)
    print(f"[ok] 数据表已创建（v4，含内置分类 + 默认账户） -> {DB_PATH}")


def seed_data() -> None:
    """写入近 3 个月的示例数据，方便查看统计图表"""
    expense_categories = ["餐饮", "交通", "购物", "娱乐", "其他"]
    notes = {
        "餐饮": ["早餐", "午饭", "晚餐", "奶茶", "火锅聚餐"],
        "交通": ["地铁", "打车", "公交", "加油"],
        "购物": ["超市采购", "衣服", "数码配件", "日用品"],
        "娱乐": ["电影", "游戏", "健身", "KTV"],
        "其他": ["话费", "水电费", "快递", ""],
    }
    db = SessionLocal()
    try:
        if db.query(Bill).count() > 0:
            print("[skip] 已存在数据，跳过示例数据写入")
            return
        today = date.today()

        # 三期：示例账户
        default = crud.ensure_default_account(db)
        accounts = [
            Account(name="招行储蓄卡", type="储蓄卡", opening_balance=20000.0, sort=1),
            Account(name="支付宝", type="支付宝", opening_balance=1500.0, sort=2),
            Account(name="微信零钱", type="微信", opening_balance=300.0, sort=3),
            Account(name="信用卡", type="信用卡", opening_balance=0.0, sort=4),
        ]
        db.add_all(accounts)
        db.flush()  # 拿到 id
        salary_acc = accounts[0]          # 工资进储蓄卡
        spend_accs = [accounts[1], accounts[2], accounts[3], default]  # 日常消费账户

        bills: list[Bill] = []
        # 近 3 个月，每月 1 号发工资
        for m in range(3):
            month_first = today.replace(day=1)
            for _ in range(m):
                month_first = (month_first - timedelta(days=1)).replace(day=1)
            bills.append(
                Bill(date=month_first, type="收入", amount=12000.0, category="工资",
                     note="月薪", account_id=salary_acc.id)
            )
        # 随机支出：近 90 天每隔 1~3 天一笔
        d = today - timedelta(days=90)
        while d <= today:
            cat = choice(expense_categories)
            bills.append(
                Bill(
                    date=d,
                    type="支出",
                    amount=round(uniform(8, 300), 2),
                    category=cat,
                    note=choice(notes[cat]),
                    account_id=choice(spend_accs).id,
                )
            )
            d += timedelta(days=randint(1, 3))
        db.add_all(bills)

        # 示例预算：当月总预算 + 两个分类预算
        this_month = today.strftime("%Y-%m")
        db.add_all(
            [
                Budget(month=this_month, category=None, amount=3000.0),
                Budget(month=this_month, category="餐饮", amount=800.0),
                Budget(month=this_month, category="娱乐", amount=500.0),
            ]
        )

        # 三期：示例转账（储蓄卡 → 支付宝 / 微信）
        db.add_all(
            [
                Transfer(date=today - timedelta(days=20), from_account_id=salary_acc.id,
                         to_account_id=accounts[1].id, amount=2000.0, note="充值支付宝"),
                Transfer(date=today - timedelta(days=5), from_account_id=salary_acc.id,
                         to_account_id=accounts[2].id, amount=500.0, note="充值微信零钱"),
            ]
        )

        # 三期：示例周期账单规则
        next_month_first = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
        db.add_all(
            [
                RecurringRule(name="工资", type="收入", amount=12000.0, category="工资",
                              account_id=salary_acc.id, frequency="每月",
                              next_date=next_month_first),
                RecurringRule(name="房租", type="支出", amount=2500.0, category="其他",
                              account_id=salary_acc.id, frequency="每月",
                              next_date=next_month_first),
                RecurringRule(name="视频会员", type="支出", amount=25.0, category="娱乐",
                              account_id=accounts[1].id, frequency="每月",
                              next_date=next_month_first),
            ]
        )

        # 四期：示例常用模板 + 自动分类规则
        db.add_all(
            [
                BillTemplate(name="早餐", type="支出", amount=12.0, category="餐饮",
                             account_id=accounts[2].id, note="早饭"),
                BillTemplate(name="地铁", type="支出", amount=6.0, category="交通",
                             account_id=accounts[2].id, note="通勤"),
                BillTemplate(name="午饭", type="支出", amount=35.0, category="餐饮",
                             account_id=accounts[1].id, note="午餐"),
            ]
        )
        db.add_all(
            [
                AutoRule(name="星巴克→餐饮", keyword="星巴克", target="category",
                         category="餐饮", priority=10),
                AutoRule(name="打车→交通", keyword="打车", target="category",
                         category="交通", priority=10),
                AutoRule(name="工资卡入账→储蓄卡", keyword="工资", target="account",
                         account_id=salary_acc.id, priority=20),
            ]
        )
        db.commit()
        print(f"[ok] 已写入 {len(bills)} 条示例账单 + 预算 + 4 个账户 + 2 笔转账 + 3 条周期规则 + 3 个模板 + 3 条规则")
    finally:
        db.close()


if __name__ == "__main__":
    args = set(sys.argv[1:])
    create_tables(reset="--reset" in args)
    if "--seed" in args:
        seed_data()

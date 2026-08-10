"""验证四期/五期升级路径：用 v4 旧结构库 + 一条真实账单，运行 ensure_latest_database，
确认缺失列被补齐、user_version 升到 4、原有数据不丢。"""
import os, sqlite3, tempfile
from pathlib import Path

# 用与 EXE 相同的后端代码（项目 venv）
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

tmp = Path(tempfile.gettempdir()) / "v4_mig_test.db"
if tmp.exists():
    tmp.unlink()

# 模拟 v4 旧库：bills 无 reviewed/source/template_id，auto_rules 无 match_mode
conn = sqlite3.connect(tmp)
c = conn.cursor()
c.executescript("""
CREATE TABLE accounts (id INTEGER PRIMARY KEY, name VARCHAR, type VARCHAR, opening_balance REAL, sort INTEGER, active BOOLEAN);
INSERT INTO accounts (id,name,type,opening_balance,sort,active) VALUES (1,'老账户','现金',0,0,1);
CREATE TABLE bills (id INTEGER PRIMARY KEY, date VARCHAR, type VARCHAR, amount REAL, category VARCHAR, note VARCHAR, account_id INTEGER);
INSERT INTO bills (id,date,type,amount,category,note,account_id) VALUES (99,'2026-01-01','支出',12.34,'交通','旧库数据',1);
CREATE TABLE categories (id INTEGER PRIMARY KEY, name VARCHAR, type VARCHAR, icon VARCHAR, sort INTEGER, active BOOLEAN, builtin BOOLEAN);
CREATE TABLE auto_rules (id INTEGER PRIMARY KEY, name VARCHAR, keyword VARCHAR, target_category VARCHAR, target_account_id INTEGER, enabled BOOLEAN);
INSERT INTO auto_rules (id,name,keyword,target_category,target_account_id,enabled) VALUES (1,'旧规则','滴滴','交通',1,1);
""")
conn.commit()
conn.close()

os.environ["FINANCE_DB"] = str(tmp)
os.environ["FINANCE_DESKTOP"] = "1"

from app import database as db
db.ensure_latest_database()

# 验证迁移结果
con = sqlite3.connect(tmp)
cur = con.cursor()
bill_cols = {r[1] for r in cur.execute("PRAGMA table_info(bills)").fetchall()}
rule_cols = {r[1] for r in cur.execute("PRAGMA table_info(auto_rules)").fetchall()}
uv = cur.execute("PRAGMA user_version").fetchone()[0]
# 旧数据是否还在
old_bill = cur.execute("SELECT id,amount,category,note FROM bills WHERE id=99").fetchone()
old_rule = cur.execute("SELECT id,keyword,match_mode FROM auto_rules WHERE id=1").fetchone()
con.close()

print("bills 补齐列:", sorted(bill_cols & {"reviewed","source","template_id"}))
print("auto_rules 补齐列:", "match_mode" in rule_cols)
print("user_version:", uv)
print("旧账单保留:", old_bill)
print("旧规则保留 + match_mode 默认值:", old_rule)
assert {"reviewed","source","template_id"} <= bill_cols, "bills 列补齐失败"
assert "match_mode" in rule_cols, "auto_rules 列补齐失败"
assert uv == 4, "user_version 未升级"
assert old_bill == (99, 12.34, "交通", "旧库数据"), "旧账单数据丢失"
assert old_rule == (1, "滴滴", "contains"), "旧规则数据/默认值异常"
print("\n✅ v4→v5 迁移验证通过：列补齐、版本升级、数据无损")
tmp.unlink()

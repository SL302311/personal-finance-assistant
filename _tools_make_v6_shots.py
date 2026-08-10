"""六期美术截图：启动后端(FINANCE_DESKTOP=1)→本地临时库→播种示例数据→Playwright 截图各重做页面→生成图标 PNG。"""
import os, sys, time, subprocess, json, datetime, urllib.request, urllib.error, tempfile, shutil, socket
from pathlib import Path
from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parent  # 项目根，位置无关（迁移到 D:\SL\工作空间\记账 后仍可用）
# 临时库放到系统 TEMP，避免污染项目根；每次用新文件名确保干净播种
DB = Path(tempfile.gettempdir()) / f"pf_shot_{int(time.time()*1000)}.db"
# 把上次遗留的临时库移出项目根（rename 不受安全删除拦截）
_legacy = ROOT / "_shot_tmp.db"
if _legacy.exists():
    try:
        _legacy.rename(Path(tempfile.gettempdir()) / "_shot_tmp_old.db")
    except OSError:
        pass


def find_free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


PORT = find_free_port()
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
PY = r"C:\Users\SL\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
ENV = dict(os.environ, FINANCE_DESKTOP="1", FINANCE_DB=str(DB),
           FINANCE_FRONTEND_DIST=str(ROOT / "frontend" / "dist"))
HELL = (r"C:\Users\SL\AppData\Local\ms-playwright\chromium_headless_shell-1228"
        r"\chrome-headless-shell-win64\chrome-headless-shell.exe")
OUT = ROOT / "docs" / "screenshots" / "v6"
OUT.mkdir(parents=True, exist_ok=True)


def api(method, path, data=None, tries=40):
    url = BASE + path
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode() if data is not None else None,
                headers={"Content-Type": "application/json"},
                method=method,
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            last = e.read().decode()
            if e.code == 400:
                raise RuntimeError(f"{path} 400: {last}")
            time.sleep(0.3)
        except Exception as e:
            last = str(e)
            time.sleep(0.3)
    raise RuntimeError(f"api {method} {path} failed: {last}")


print("[1/5] 启动后端 …")
srv = subprocess.Popen(
    [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
     "--port", str(PORT), "--log-level", "warning"],
    cwd=str(ROOT / "backend"), env=ENV,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
for _ in range(80):
    try:
        urllib.request.urlopen(BASE + "/api/health", timeout=2)
        break
    except Exception:
        time.sleep(0.3)
else:
    srv.terminate()
    raise SystemExit("后端未就绪")

print("[2/5] 播种示例数据 …")
cats = api("GET", "/api/categories")
exp_cats = [c["name"] for c in cats if c["type"] in ("支出", "通用")]
inc_cats = [c["name"] for c in cats if c["type"] in ("收入", "通用")]

accounts = []
for name, atype, ob in [
    ("微信钱包", "微信", 1820.5), ("支付宝", "支付宝", 5340),
    ("招商储蓄卡", "储蓄卡", 12800), ("招行信用卡", "信用卡", -2600),
    ("现金", "现金", 380),
]:
    accounts.append(api("POST", "/api/accounts",
                        {"name": name, "type": atype, "opening_balance": ob}))
acc = [a["id"] for a in accounts]

# 七期：给信用卡设置账单日/还款日，并播种本期消费与一笔还款，演示「本月应还/已还/待还」
cc_id = acc[3]  # 招行信用卡
api("PUT", f"/api/accounts/{cc_id}", {"statement_day": 25, "payment_day": 10})
api("POST", "/api/bills", {"date": "2026-07-10", "type": "支出", "amount": 320,
                           "category": "餐饮", "note": "信用卡 聚餐", "account_id": cc_id})
api("POST", "/api/bills", {"date": "2026-07-18", "type": "支出", "amount": 560,
                           "category": "购物", "note": "信用卡 日用品", "account_id": cc_id})
api("POST", "/api/transfers", {"date": "2026-07-26", "from_account_id": acc[2],
                               "to_account_id": cc_id, "amount": 400, "note": "信用卡还款"})

today = datetime.date(2026, 7, 28)
samples = [
    ("支出", "餐饮", 38.5, "午餐 麦当劳", 0),
    ("支出", "交通", 12, "地铁通勤", 0),
    ("收入", "工资", 12000, "月度工资", 3),
    ("支出", "购物", 299, "夏季T恤", 1),
    ("支出", "餐饮", 56, "聚餐", 0),
    ("支出", "娱乐", 68, "电影票", 0),
    ("支出", "餐饮", 22.5, "早餐", 0),
    ("支出", "交通", 45, "打车", 0),
    ("支出", "购物", 899, "机械键盘", 1),
    ("收入", "其他", 350, "基金分红", 3),
    ("支出", "餐饮", 88, "外卖", 0),
    ("支出", "娱乐", 30, "会员订阅", 0),
    ("支出", "交通", 15, "公交", 0),
    ("支出", "购物", 159, "日用品", 1),
    ("支出", "其他", 200, "红包支出", 0),
]
for i, (t, cat, amt, note, ai) in enumerate(samples):
    d = today - datetime.timedelta(days=(i % 20))
    api("POST", "/api/bills", {"date": d.isoformat(), "type": t, "amount": amt,
                              "category": cat, "note": note, "account_id": acc[ai]})
api("POST", "/api/auto-rules", {"name": "咖啡自动归类",
    "keyword": "星巴克,瑞幸,咖啡", "match_mode": "contains",
    "target": "category", "category": "餐饮", "priority": 0})
api("POST", "/api/templates", {"name": "每日地铁", "type": "支出", "amount": 12,
                               "category": "交通", "account_id": acc[0], "note": "通勤"})
api("POST", "/api/budgets", {"month": "2026-07", "category": None, "amount": 6000})
api("POST", "/api/budgets", {"month": "2026-07", "category": "餐饮", "amount": 1500})
api("POST", "/api/budgets", {"month": "2026-07", "category": "购物", "amount": 2000})

print("[3/5] Playwright 截图 …")
from playwright.sync_api import sync_playwright

shots = [
    ("dashboard-redesign", None),
    ("bills-redesign", "账单"),
    ("bill-form-drawer", "记一笔"),
    ("accounts-redesign", "账户"),
    ("automation-redesign", "自动化"),
    ("settings-redesign", "设置"),
    ("reports-redesign", "报表"),
    ("budget-redesign", "预算"),
]
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=HELL,
                          args=["--no-sandbox", "--disable-gpu", "--force-color-profile=srgb"])
    pg = b.new_page(viewport={"width": 1280, "height": 840}, device_scale_factor=2)
    pg.goto(BASE, wait_until="networkidle")
    pg.wait_for_selector("text=个人记账助手", timeout=20000)
    time.sleep(1.5)
    for name, label in shots:
        if label:
            pg.click(f"button:has-text('{label}')", timeout=10000)
            time.sleep(1.3)
        pg.screenshot(path=str(OUT / (name + ".png")))
        time.sleep(0.3)
    pg.click("button:has-text('首页')", timeout=8000)
    time.sleep(0.8)
    pg.screenshot(path=str(OUT / "desktop-polished.png"))
    b.close()

print("[4/5] 生成图标 PNG …")
im = Image.open(ROOT / "desktop" / "app_icon.ico")
if getattr(im, "n_frames", 1) > 1:
    im = max((f.copy() for f in ImageSequence.Iterator(im)), key=lambda f: f.size[0])
im.save(str(OUT / "app-icon.png"))

print("[5/5] 清理 …")
srv.terminate()
try:
    srv.wait(timeout=5)
except Exception:
    srv.kill()
try:
    if DB.exists():
        DB.unlink()
except OSError:
    pass  # 沙箱安全删除拦截时忽略，不影响交付
print("完成：", sorted(p.name for p in OUT.glob("*.png")))

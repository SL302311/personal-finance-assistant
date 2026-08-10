"""十期截图 45-52：桌面启动、导入中心、同步预览、净资产趋势、移动端"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND))

# 找空闲端口
def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p

API_PORT = free_port()
PREVIEW_PORT = free_port()

# 种子数据
os.environ["FINANCE_DB"] = tempfile.NamedTemporaryFile(delete=False, suffix=".db").name
os.environ["FINANCE_DESKTOP"] = "1"

# 启动后端
server = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(API_PORT)],
    cwd=str(BACKEND),
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
time.sleep(3)

# 种子：账户 + 账单 + 净资产快照
import httpx
r = httpx.post(f"http://127.0.0.1:{API_PORT}/api/accounts", json={"name": "工资卡", "type": "储蓄卡", "opening_balance": 10000})
r = httpx.post(f"http://127.0.0.1:{API_PORT}/api/accounts", json={"name": "招行信用卡", "type": "信用卡", "opening_balance": 0, "statement_day": 5, "payment_day": 25})
r = httpx.post(f"http://127.0.0.1:{API_PORT}/api/accounts", json={"name": "零钱", "type": "微信", "opening_balance": 500})
accts = httpx.get(f"http://127.0.0.1:{API_PORT}/api/accounts").json()
salary_acct = next(a for a in accts if a["name"] == "工资卡")
cc_acct = next(a for a in accts if a["name"] == "招行信用卡")
# 账单
for amt, cat, note, typ, aid in [
    (8000, "工资", "7月薪资", "收入", salary_acct["id"]),
    (35, "餐饮", "午餐", "支出", salary_acct["id"]),
    (200, "交通", "打车", "支出", salary_acct["id"]),
    (1500, "购物", "网购", "支出", cc_acct["id"]),
    (50, "餐饮", "咖啡", "支出", salary_acct["id"]),
]:
    httpx.post(f"http://127.0.0.1:{API_PORT}/api/bills", json={
        "date": "2026-07-28", "type": typ, "amount": amt, "category": cat, "note": note, "account_id": aid,
    })
# 净资产快照
httpx.post(f"http://127.0.0.1:{API_PORT}/api/net-worth/snapshot")

# 启动前端 vite preview
preview = subprocess.Popen(
    [sys.executable, "-m", "http.server", str(PREVIEW_PORT), "--directory", str(FRONTEND / "dist")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
time.sleep(2)

# playwright 截图
from playwright.sync_api import sync_playwright

API_BASE = f"http://127.0.0.1:{API_PORT}"
FRONT_BASE = f"http://127.0.0.1:{PREVIEW_PORT}"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(device_scale_factor=2, viewport={"width": 1280, "height": 800})
    page = context.new_page()

    # 45-桌面启动首页
    page.goto(FRONT_BASE)
    page.wait_for_load_state("networkidle")
    time.sleep(1)
    page.screenshot(path=str(DOCS / "45-desktop-launch.png"), full_page=False)
    print("45-desktop-launch.png done")

    # 46-导入中心
    page.goto(f"{FRONT_BASE}/#mode=mobile")
    # Actually we need ?mode=mobile for mobile. For desktop import center, navigate via nav
    # Simpler: just go to the page by clicking navigate
    page.goto(FRONT_BASE)
    page.wait_for_load_state("networkidle")
    time.sleep(0.5)
    # Click "导入中心" nav item
    page.locator("button", has_text="导入中心").first.click()
    time.sleep(0.5)
    page.screenshot(path=str(DOCS / "46-import-preview.png"), full_page=False)
    print("46-import-preview.png done")

    # 47-同步中心
    page.locator("button", has_text="设置").first.click()
    time.sleep(0.5)
    page.screenshot(path=str(DOCS / "47-sync-export.png"), full_page=False)
    print("47-sync-export.png done")

    # 48-净资产趋势
    page.locator("button", has_text="净资产趋势").first.click()
    time.sleep(0.5)
    page.screenshot(path=str(DOCS / "48-net-worth-trend.png"), full_page=False)
    print("48-net-worth-trend.png done")

    # 49-移动首页 (mobile mode via ?mode=mobile)
    mobile_ctx = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=3,
        is_mobile=True,
        has_touch=True,
    )
    mobile_page = mobile_ctx.new_page()
    mobile_page.goto(f"{FRONT_BASE}/?mode=mobile")
    mobile_page.wait_for_load_state("networkidle")
    time.sleep(1)
    mobile_page.screenshot(path=str(DOCS / "49-mobile-home.png"), full_page=False)
    print("49-mobile-home.png done")

    # 50-移动记账
    mobile_page.locator("button", has_text="记一笔").first.click()
    time.sleep(0.5)
    mobile_page.screenshot(path=str(DOCS / "50-mobile-add.png"), full_page=False)
    print("50-mobile-add.png done")

    # 51-移动设置（同步包导出）
    mobile_page.locator("button", has_text="设置").first.click()
    time.sleep(0.5)
    mobile_page.screenshot(path=str(DOCS / "51-mobile-sync.png"), full_page=False)
    print("51-mobile-sync.png done")

    # Cleanup
    mobile_ctx.close()
    browser.close()

# 清理
server.terminate()
preview.terminate()
try:
    os.unlink(os.environ["FINANCE_DB"])
except OSError:
    pass

print("\n全部截图完成")

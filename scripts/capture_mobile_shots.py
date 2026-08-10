"""T9 移动端截图（39-44）：用 vite preview 托管前端/dist，Playwright 移动模拟。
先向 IndexedDB 注入样例数据（含一张逾期的信用卡），再逐屏截图。
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
DOCS = ROOT / "docs"
NODE = r"C:\Users\SL\.workbuddy\binaries\node\versions\22.22.2\node.exe"
PY = r"C:\Users\SL\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
PORT = "5180"
BASE = f"http://127.0.0.1:{PORT}"

# 启动 vite preview 托管 frontend/dist
print("starting vite preview ...")
prev_log = ROOT / "scripts" / "_preview.log"
prev = subprocess.Popen(
    [NODE, "node_modules/vite/bin/vite.js", "preview", "--host", "127.0.0.1", "--port", PORT, "--strictPort"],
    cwd=str(FRONTEND),
    stdout=open(prev_log, "w", encoding="utf-8", errors="replace"),
    stderr=subprocess.STDOUT,
)
for _ in range(40):
    time.sleep(0.5)
    try:
        import urllib.request
        urllib.request.urlopen(BASE + "/", timeout=1)
        print("preview ready")
        break
    except Exception:
        if prev.poll() is not None:
            print("preview exited")
            break
else:
    print("preview not ready; log tail:")
    print(prev_log.read_text(encoding="utf-8", errors="replace")[-400:])
    prev.terminate()
    sys.exit(1)

seed_js = r"""
async () => {
  function openDB(){return new Promise((res,rej)=>{const r=indexedDB.open('personal-finance-mobile',1);r.onupgradeneeded=()=>{const db=r.result;if(!db.objectStoreNames.contains('accounts'))db.createObjectStore('accounts',{keyPath:'id',autoIncrement:true});if(!db.objectStoreNames.contains('bills'))db.createObjectStore('bills',{keyPath:'id',autoIncrement:true});};r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});}
  const db = await openDB();
  const tx = db.transaction(['accounts','bills'],'readwrite');
  const a = tx.objectStore('accounts'); const b = tx.objectStore('bills');
  const accounts=[
    {id:1,name:'招商银行信用卡',type:'信用卡',opening_balance:0,balance:-3748,active:true,statement_day:5,payment_day:25,sort:0},
    {id:2,name:'微信钱包',type:'微信',opening_balance:2000,balance:2000,active:true,sort:1},
    {id:3,name:'现金',type:'现金',opening_balance:500,balance:500,active:true,sort:2}
  ];
  const bills=[
    {id:1,date:'2026-07-20',type:'支出',amount:128,category:'餐饮',note:'午餐',account_id:1,reviewed:false,source:'manual',template_id:null},
    {id:2,date:'2026-07-21',type:'支出',amount:45.5,category:'交通',note:'地铁',account_id:2,reviewed:false,source:'manual',template_id:null},
    {id:3,date:'2026-07-22',type:'收入',amount:8000,category:'工资',note:'七月工资',account_id:2,reviewed:false,source:'manual',template_id:null},
    {id:4,date:'2026-07-25',type:'支出',amount:3560,category:'购物',note:'数码',account_id:1,reviewed:false,source:'manual',template_id:null},
    {id:5,date:'2026-07-26',type:'支出',amount:60,category:'餐饮',note:'晚餐',account_id:1,reviewed:false,source:'manual',template_id:null}
  ];
  accounts.forEach(x=>a.put(x)); bills.forEach(x=>b.put(x));
  await new Promise((res,rej)=>{tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);});
  db.close();
  return 'seeded';
}
"""

shot = f"""
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE = {repr(BASE)}
DOCS = Path({repr(str(DOCS))})
SEED = '''{seed_js}'''
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(viewport={{"width":390,"height":844}}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(BASE + "/?mode=mobile", wait_until="domcontentloaded")
    pg.wait_for_selector("text=净资产", timeout=20000)
    # 注入样例数据后重载
    pg.evaluate(SEED)
    pg.reload()
    pg.wait_for_selector("text=净资产", timeout=20000)
    pg.wait_for_timeout(800)

    # 39 首页
    pg.screenshot(path=DOCS/"39-mobile-home.png")
    print("39 done")

    # 40 记一笔
    pg.locator("nav button:has-text('记一笔')").click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=DOCS/"40-mobile-quickadd.png")
    print("40 done")

    # 41 账单
    pg.locator("nav button:has-text('账单')").click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=DOCS/"41-mobile-bills.png")
    print("41 done")

    # 42 账户
    pg.locator("nav button:has-text('账户')").click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=DOCS/"42-mobile-accounts.png")
    print("42 done")

    # 43 设置
    pg.locator("nav button:has-text('设置')").click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=DOCS/"43-mobile-settings.png")
    print("43 done")

    # 44 信用卡逾期告警特写（首页信用卡卡片整行）
    pg.locator("nav button:has-text('首页')").click()
    pg.wait_for_timeout(500)
    el = pg.locator("ul li:has-text('招商银行信用卡')").first
    el.screenshot(path=DOCS/"44-mobile-overdue.png")
    print("44 done")
    b.close()
print("✅ mobile shots done")
"""

tmp = ROOT / "scripts" / "_mobile_shot.py"
tmp.write_text(shot, encoding="utf-8")
r = subprocess.run([PY, str(tmp)], capture_output=True, text=True, cwd=str(ROOT))
print(r.stdout)
if r.stderr:
    print("STDERR:", r.stderr[-800:])
prev.terminate()
sys.exit(r.returncode)

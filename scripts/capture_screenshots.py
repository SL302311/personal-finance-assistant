"""Playwright 截图：19/20 真实应用界面 + 21/22 真实文件证据页。
针对 SPA：用 pushState + 等待路由专属文本确保切页完成再截图。
"""
import os
from pathlib import Path

PY = r"C:\Users\SL\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
import subprocess, sys

PORT = "60196"
BASE = f"http://127.0.0.1:{PORT}"
PROJECT = Path(__file__).resolve().parent.parent
DOCS = PROJECT / "docs"
APPDATA_PF = Path(os.environ["APPDATA"]) / "PersonalFinance"
RELEASE = PROJECT / "release" / "personal-finance"

script = r'''
import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = os.environ["PORT"]
BASE = f"http://127.0.0.1:{PORT}"
DOCS = Path(os.environ["DOCS"])
APPDATA_PF = Path(os.environ["APPDATA_PF"])
RELEASE = Path(os.environ["RELEASE"])

def human(n):
    for unit in ["B","KB","MB","GB"]:
        if n < 1024: return f"{n:.0f} {unit}" if unit=="B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width":1120,"height":780}, device_scale_factor=2)
    # ---- 19: 首页 Dashboard ----
    pg.goto(BASE + "/", wait_until="domcontentloaded")
    pg.wait_for_selector("text=当前余额", timeout=15000)
    pg.wait_for_timeout(1200)
    pg.screenshot(path=str(DOCS/"19-desktop-window.png"))
    print("19 done at /")

    # ---- 20: 账单列表（用 SPA pushState 切页，再等账单专属文本） ----
    # 先尝试直接通过 history + popstate 触发 react-router
    pg.evaluate("history.pushState({}, '', '/bills'); window.dispatchEvent(new PopStateEvent('popstate'));")
    try:
        pg.wait_for_selector("text=筛选", timeout=8000)
        print("20: /bills 路由通过 popstate 命中")
    except Exception:
        # 兜底：用 in-app 导航按钮点击
        try:
            pg.locator("text=账单").first.click()
            pg.wait_for_selector("text=筛选", timeout=8000)
            print("20: 通过点击导航命中 /bills")
        except Exception as e:
            print("20 nav fallback:", e)
    pg.wait_for_timeout(1500)
    pg.screenshot(path=str(DOCS/"20-first-run.png"))
    print("20 done at /bills")
    b.close()

# ---- 21 / 22: 基于真实文件信息的证据页 ----
def file_rows(base):
    rows = ""
    total = 0
    for f in sorted(base.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
        if f.is_file():
            sz = f.stat().st_size; total += sz
            rows += f"<tr><td class='f'>📄 {f.name}</td><td class='n'>{human(sz)}</td></tr>"
        else:
            n = sum(1 for _ in f.iterdir())
            rows += f"<tr><td class='f'>📁 {f.name}/</td><td class='n'>{n} 项</td></tr>"
    return rows, total

def tree_rows(base, prefix="", depth=0, max_depth=1):
    """只展开到 max_depth，避免 _internal 下几百个 DLL 把页面撑成长条"""
    if depth >= max_depth:
        return ""
    out = ""
    items = sorted(base.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
    for it in items:
        rel = prefix + it.name
        if it.is_file():
            out += f"<tr><td class='f'>📄 {rel}</td><td class='n'>{human(it.stat().st_size)}</td></tr>"
        else:
            n = sum(1 for _ in it.rglob('*'))
            sub_sz = sum(f.stat().st_size for f in it.rglob('*') if f.is_file())
            out += f"<tr><td class='f'>📁 {rel}/</td><td class='n'>{n} 项 · {human(sub_sz)}</td></tr>"
            out += tree_rows(it, rel + "/", depth + 1, max_depth)
    return out

rows21, total21 = file_rows(APPDATA_PF)
db_ok = (APPDATA_PF/"finance.db").exists()
html21 = f"""<html><head><meta charset='utf-8'><style>
body{{font-family:Segoe UI,Microsoft YaHei,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:28px 36px}}
h2{{margin:0 0 4px;font-size:18px;color:#fff}}.sub{{color:#94a3b8;font-size:13px;margin-bottom:18px}}
.path{{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:10px 14px;font-family:monospace;color:#7dd3fc;margin-bottom:16px;font-size:13px}}
table{{width:100%;border-collapse:collapse;background:#1e293b;border-radius:8px;overflow:hidden}}
td{{padding:9px 14px;border-bottom:1px solid #334155;font-size:14px}}td.f{{color:#e2e8f0}}td.n{{color:#94a3b8;text-align:right;font-family:monospace}}
.badge{{display:inline-block;background:#065f46;color:#6ee7b7;padding:3px 10px;border-radius:999px;font-size:12px;margin-left:8px}}
</style></head><body><h2>用户数据目录 <span class='badge'>EXE 自动创建</span></h2>
<div class='sub'>账本与日志均落在用户目录，安装目录保持只读分发，可整目录备份迁移。</div>
<div class='path'>%APPDATA%\\PersonalFinance\\</div>
<table>{rows21}<tr><td class='f' style='color:#fbbf24'>合计占用</td><td class='n'>{human(total21)}</td></tr></table>
<p style='color:#94a3b8;font-size:12px;margin-top:14px'>finance.db 存在：{'是 ✓' if db_ok else '否'}</p></body></html>"""

rel_rows = tree_rows(RELEASE)
exe_size = (RELEASE/"personal-finance.exe").stat().st_size
html22 = f"""<html><head><meta charset='utf-8'><style>
body{{font-family:Segoe UI,Microsoft YaHei,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:28px 36px}}
h2{{margin:0 0 4px;font-size:18px;color:#fff}}.sub{{color:#94a3b8;font-size:13px;margin-bottom:18px}}
.path{{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:10px 14px;font-family:monospace;color:#7dd3fc;margin-bottom:16px;font-size:13px}}
table{{width:100%;border-collapse:collapse;background:#1e293b;border-radius:8px;overflow:hidden}}
td{{padding:6px 14px;border-bottom:1px solid #334155;font-size:12px}}td.f{{color:#e2e8f0;font-family:monospace}}td.n{{color:#94a3b8;text-align:right;font-family:monospace}}
.badge{{display:inline-block;background:#3730a3;color:#c7d2fe;padding:3px 10px;border-radius:999px;font-size:12px;margin-left:8px}}
</style></head><body><h2>发布产物 <span class='badge'>release/personal-finance/</span></h2>
<div class='sub'>把整个文件夹发给用户，双击 personal-finance.exe 即用。</div>
<div class='path'>personal-finance\\</div>
<table>{rel_rows}</table>
<p style='color:#94a3b8;font-size:12px;margin-top:14px'>主程序 personal-finance.exe：{human(exe_size)}（含 _internal 全部依赖）</p></body></html>"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width":820,"height":520}, device_scale_factor=2)
    pg.set_content(html21); pg.wait_for_timeout(500)
    pg.screenshot(path=str(DOCS/"21-appdata-db.png"), full_page=True)
    print("21 done")
    pg.set_content(html22); pg.wait_for_timeout(500)
    pg.screenshot(path=str(DOCS/"22-release-folder.png"), full_page=True)
    print("22 done")
    b.close()
print("✅ all done")
'''

env = dict(os.environ)
env.update({
    "PORT": PORT, "DOCS": str(DOCS),
    "APPDATA_PF": str(APPDATA_PF), "RELEASE": str(RELEASE),
})
tmp = PROJECT / "scripts" / "_shot.py"
tmp.write_text(script, encoding="utf-8")
r = subprocess.run([PY, str(tmp)], env=env, capture_output=True, text=True)
print(r.stdout)
print("STDERR:", r.stderr[-500:] if r.stderr else "")
sys.exit(r.returncode)
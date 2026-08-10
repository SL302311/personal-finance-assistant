"""仅重新生成 22-release-folder.png（之前的递归把 _internal 全部列出导致图片过长）。
本次只展开 release/personal-finance/ 第一层；_internal 给总数 + 总大小摘要。"""
import os
from pathlib import Path

PY = r"C:\Users\SL\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
import subprocess, sys

PROJECT = Path(__file__).resolve().parent.parent
RELEASE = PROJECT / "release" / "personal-finance"
DOCS = PROJECT / "docs"

script = r'''
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

DOCS = Path(os.environ["DOCS"])
RELEASE = Path(os.environ["RELEASE"])

def human(n):
    for u in ["B","KB","MB","GB"]:
        if n < 1024: return f"{n:.0f} {u}" if u=="B" else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"

rows = ""
total = 0
for it in sorted(RELEASE.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
    if it.is_file():
        sz = it.stat().st_size; total += sz
        rows += f"<tr><td class='f'>📄 {it.name}</td><td class='n'>{human(sz)}</td></tr>"
    else:
        sub_files = [f for f in it.rglob('*') if f.is_file()]
        n_files = len(sub_files)
        sub_sz = sum(f.stat().st_size for f in sub_files)
        total += sub_sz
        # 仅展示 _internal 下前 8 个有代表性的条目（避免页面过长），其余折叠
        children = sorted(it.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
        sample = ""
        for c in children[:10]:
            if c.is_file():
                sample += f"<tr class='sub'><td class='f'>📄 {c.name}</td><td class='n'>{human(c.stat().st_size)}</td></tr>"
        more = len(children) - 10
        more_row = f"<tr class='sub'><td class='f' style='color:#64748b'>… 及其他 {more} 个文件（PyInstaller COLLECT 模式标准结构）</td><td class='n'></td></tr>" if more > 0 else ""
        rows += f"<tr><td class='f'>📁 {it.name}/</td><td class='n'>{n_files} 个文件 · {human(sub_sz)}</td></tr>{sample}{more_row}"

exe_size = (RELEASE/"personal-finance.exe").stat().st_size
html = f"""<html><head><meta charset='utf-8'><style>
body{{font-family:Segoe UI,Microsoft YaHei,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:28px 36px}}
h2{{margin:0 0 4px;font-size:18px;color:#fff}}.sub{{color:#94a3b8;font-size:13px;margin-bottom:18px}}
.path{{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:10px 14px;font-family:monospace;color:#7dd3fc;margin-bottom:16px;font-size:13px}}
table{{width:100%;border-collapse:collapse;background:#1e293b;border-radius:8px;overflow:hidden}}
td{{padding:7px 14px;border-bottom:1px solid #334155;font-size:13px}}td.f{{color:#e2e8f0;font-family:monospace}}td.n{{color:#94a3b8;text-align:right;font-family:monospace}}
tr.sub td{{font-size:11px;color:#94a3b8;background:#0b1220}}
.badge{{display:inline-block;background:#3730a3;color:#c7d2fe;padding:3px 10px;border-radius:999px;font-size:12px;margin-left:8px}}
</style></head><body>
<h2>发布产物 <span class='badge'>release/personal-finance/</span></h2>
<div class='sub'>把整个文件夹发给用户，双击 personal-finance.exe 即用，无需安装。</div>
<div class='path'>personal-finance\\</div>
<table>{rows}<tr><td class='f' style='color:#fbbf24'>合计</td><td class='n'>{human(total)}</td></tr></table>
<p style='color:#94a3b8;font-size:12px;margin-top:14px'>主程序 personal-finance.exe：{human(exe_size)} · _internal/ 为 PyInstaller COLLECT 模式依赖（Python / FastAPI / uvicorn / pywebview / 前端 dist）</p>
</body></html>"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width":820,"height":600}, device_scale_factor=2)
    pg.set_content(html); pg.wait_for_timeout(500)
    pg.screenshot(path=str(DOCS/"22-release-folder.png"), full_page=True)
    b.close()
print("22 done")
'''

env = dict(os.environ)
env["DOCS"] = str(DOCS); env["RELEASE"] = str(RELEASE)
tmp = PROJECT / "scripts" / "_shot22.py"
tmp.write_text(script, encoding="utf-8")
r = subprocess.run([PY, str(tmp)], env=env, capture_output=True, text=True)
print(r.stdout); print(r.stderr[-300:] if r.stderr else "")
sys.exit(r.returncode)
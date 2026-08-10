"""个人记账助手 —— Windows 桌面启动器（六期）

双击 personal-finance.exe 即进入应用：自动建库、启动后端、打开原生窗口。
六期增强：
- 系统托盘常驻：关闭窗口 = 最小化到托盘（不退出）；托盘菜单「显示窗口 / 退出」。
- 启动 splash：窗口先显示品牌加载页，后端 health 就绪后再切换到应用。
- 无显示环境降级：webview/托盘不可用时回退浏览器打开 + 进程保活。

打包说明：PyInstaller 会静态分析本文件顶部的 `from app.main import app`，
从而把 backend/app 包与 fastapi/uvicorn/sqlalchemy 等依赖一并打进 EXE。
前端产物 frontend/dist 与 desktop/app_icon.ico 作为数据文件随包分发。
"""
import os
import sys
import socket
import time
import threading
import webbrowser
import subprocess
from pathlib import Path

# 资源基准目录：打包后为 sys._MEIPASS，开发态为项目根（launcher.py 的上级）
BASE_DIR = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]

# 必须先设置桌面环境变量，再导入 app（导入即触发建库/迁移，会读取数据目录）
_APPDATA = os.environ.get("APPDATA") or str(Path.home())
DATA_DIR = Path(_APPDATA) / "PersonalFinance"
os.environ["FINANCE_DESKTOP"] = "1"
os.environ["DESKTOP_DATA_DIR"] = str(DATA_DIR)
os.environ["FINANCE_FRONTEND_DIST"] = str(BASE_DIR / "frontend" / "dist")

# 开发态：把 backend 目录加入路径（打包后 app 已内联进 EXE，此路径不存在也不影响）
sys.path.insert(0, str(BASE_DIR / "backend"))

# 日志目录（用户数据目录下的 logs）
LOG_DIR = DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "launcher.log"

ICON_PATH = BASE_DIR / "desktop" / "app_icon.ico"

# 顶层导入：PyInstaller 借此把 app 包及全部后端依赖打进 EXE
import uvicorn  # noqa: E402
from app.main import app  # noqa: E402

APP_TITLE = "个人记账助手"

SPLASH_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>个人记账助手</title>
<style>
  html,body{height:100%;margin:0}
  body{display:flex;align-items:center;justify-content:center;background:#F5F7F8;
       font-family:"Microsoft YaHei UI","Segoe UI",sans-serif;color:#172033}
  .box{text-align:center}
  .logo{width:72px;height:72px;border-radius:16px;background:#245B54;margin:0 auto 20px;
        display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden}
  .logo::after{content:"";position:absolute;right:14px;top:0;width:8px;height:26px;background:#A66F2B}
  .lines{width:34px}
  .lines i{display:block;height:3px;background:#fff;border-radius:2px;margin:6px 0;opacity:.92}
  .lines i:nth-child(2){width:76%}
  .lines i:nth-child(3){width:52%}
  h1{font-size:18px;font-weight:600;margin:0 0 8px}
  p{font-size:13px;color:#5B6472;margin:0}
  .bar{width:160px;height:4px;border-radius:2px;background:#E4E7EC;margin:18px auto 0;overflow:hidden}
  .bar i{display:block;height:100%;width:40%;border-radius:2px;background:#245B54;
         animation:slide 1.1s ease-in-out infinite}
  @keyframes slide{0%{transform:translateX(-100%)}100%{transform:translateX(400%)}}
</style></head><body>
  <div class="box">
    <div class="logo"><div class="lines"><i></i><i></i><i></i></div></div>
    <h1>个人记账助手</h1>
    <p>正在启动本地服务…</p>
    <div class="bar"><i></i></div>
  </div>
</body></html>"""


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print(line, flush=True)


def find_free_port() -> int:
    """绑定到 127.0.0.1:0 拿到操作系统分配的自由端口"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_health(url: str, timeout: float = 15.0) -> bool:
    import urllib.request

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


def open_browser_shell(url: str) -> subprocess.Popen | None:
    """优先用 Edge app 模式打开本地应用，失败时退回系统默认浏览器。"""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
    ]
    for exe in candidates:
        if exe.exists():
            try:
                return subprocess.Popen([str(exe), f"--app={url}", "--new-window"])
            except Exception as e:
                log(f"Edge app 模式启动失败：{e}")
                break
    webbrowser.open(url)
    return None


class DesktopApp:
    """托盘 + 窗口生命周期管理。

    关键约定：
    - 用户点窗口 X → closing 事件返回 False 取消关闭，改为 hide() 到托盘。
    - 托盘「显示窗口」→ window.show()。
    - 托盘「退出」→ 置 quitting 标志后 destroy 窗口，webview.start() 返回，主流程收尾。
    """

    def __init__(self, url: str, server: "uvicorn.Server") -> None:
        self.url = url
        self.server = server
        self.window = None
        self.tray = None
        self.quitting = False
        self._notified_hide = False

    # ---------- 窗口 ----------
    def on_closing(self) -> bool:
        """窗口关闭事件：非退出状态下取消关闭，最小化到托盘。"""
        if self.quitting or self.tray is None:
            return True  # 允许真正关闭
        try:
            self.window.hide()
            if not self._notified_hide:
                self._notified_hide = True
                try:
                    self.tray.notify("已最小化到系统托盘，双击图标可重新打开", APP_TITLE)
                except Exception:
                    pass
        except Exception as e:
            log(f"隐藏窗口失败：{e}")
            return True
        return False  # 取消关闭

    def show_window(self, *_args) -> None:
        try:
            if self.window is not None:
                self.window.show()
                try:
                    self.window.restore()
                except Exception:
                    pass
        except Exception as e:
            log(f"显示窗口失败：{e}")

    def quit_app(self, *_args) -> None:
        log("托盘退出")
        self.quitting = True
        try:
            if self.window is not None:
                self.window.destroy()
        except Exception:
            pass

    # ---------- 托盘 ----------
    def start_tray(self) -> None:
        try:
            import pystray
            from PIL import Image

            image = Image.open(ICON_PATH) if ICON_PATH.exists() else Image.new("RGB", (64, 64), "#245B54")
            menu = pystray.Menu(
                pystray.MenuItem("显示窗口", self.show_window, default=True),
                pystray.MenuItem("退出", self.quit_app),
            )
            self.tray = pystray.Icon("personal-finance", image, APP_TITLE, menu)
            threading.Thread(target=self.tray.run, daemon=True).start()
            log("系统托盘已启动")
        except Exception as e:
            self.tray = None
            log(f"托盘不可用（{e}），关闭窗口将直接退出")

    def stop_tray(self) -> None:
        try:
            if self.tray is not None:
                self.tray.stop()
        except Exception:
            pass


def main() -> None:
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"
    log(f"启动后端，端口 {port}，数据目录 {DATA_DIR}")

    log("创建后端配置")
    config = uvicorn.Config(
        app, host="127.0.0.1", port=port, log_level="warning", access_log=False, log_config=None
    )
    log("创建后端服务")
    server = uvicorn.Server(config)
    log("后端服务已创建")

    def run_server() -> None:
        try:
            server.run()
        except Exception as e:  # pragma: no cover
            log(f"后端异常：{e}")

    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()
    log("后端线程已启动")

    desktop = DesktopApp(url, server)
    log("桌面壳初始化")

    use_native_webview = os.environ.get("FINANCE_USE_PYWEBVIEW") == "1"

    try:
        log(f"桌面壳模式：{'pywebview' if use_native_webview else 'browser-shell'}")
        if not use_native_webview:
            raise RuntimeError("默认使用浏览器应用壳；如需实验性原生窗口，设置 FINANCE_USE_PYWEBVIEW=1")
        import webview

        desktop.start_tray()
        log("打开原生窗口（splash）")
        window = webview.create_window(
            APP_TITLE, html=SPLASH_HTML, width=1120, height=780, min_size=(900, 600)
        )
        desktop.window = window
        window.events.closing += desktop.on_closing

        def after_start() -> None:
            """webview 主循环起来后：等后端就绪，再从 splash 切换到应用页。"""
            if wait_health(url):
                log(f"后端就绪：{url}，加载应用")
                try:
                    window.load_url(url)
                except Exception as e:
                    log(f"加载应用页失败：{e}")
            else:
                log("错误：后端在限定时间内未就绪，请查看日志 " + str(LOG_FILE))
                try:
                    window.load_html(
                        "<h2 style='font-family:sans-serif;color:#C2413B;text-align:center;margin-top:120px'>"
                        "启动失败：后端未就绪<br><small style='color:#5B6472'>日志见 "
                        + str(LOG_FILE) + "</small></h2>"
                    )
                except Exception:
                    pass

        webview.start(after_start)
    except Exception as e:
        log(f"WebView 启动失败（{e}），改用默认浏览器打开")
        desktop.start_tray()
        if wait_health(url):
            log(f"后端就绪：{url}")
            open_browser_shell(url)
        try:
            while not desktop.quitting:  # 兜底：保持进程存活
                time.sleep(1)
        except KeyboardInterrupt:
            pass

    # 窗口销毁后优雅退出：停托盘、停后端
    desktop.stop_tray()
    server.should_exit = True
    thread.join(timeout=5)
    log("已退出")
    sys.exit(0)


if __name__ == "__main__":
    main()

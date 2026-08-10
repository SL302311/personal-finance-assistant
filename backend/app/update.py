"""六期：更新检查（占位实现，不自动下载替换，避免损坏运行中的 EXE）

配置来源（按顺序）：
1. 环境变量 FINANCE_UPDATE_URL
2. 用户数据目录下的 update.json：{"update_url": "https://.../manifest.json"}
3. 均无 → 禁用更新检查

manifest 期望 JSON：{"version": "6.0.1", "url": "https://.../download", "notes": "..."}
"""
import json
import os
import urllib.request
from pathlib import Path

from .database import user_data_dir

CURRENT_VERSION = "10.0.0"


def _update_manifest_url() -> str | None:
    env = os.environ.get("FINANCE_UPDATE_URL")
    if env:
        return env.strip()
    cfg = user_data_dir() / "update.json"
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            url = data.get("update_url")
            if url:
                return url
        except Exception:
            pass
    return None


def parse_version(v: str) -> tuple[int, ...]:
    parts: list[int] = []
    for p in v.split("."):
        num = ""
        for ch in p:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    # 补齐到 3 段，便于比较
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def check_update(current_version: str = CURRENT_VERSION) -> dict:
    url = _update_manifest_url()
    if not url:
        return {"enabled": False, "current": current_version}
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "PersonalFinance-UpdateChecker"}
        )
        with urllib.request.urlopen(req, timeout=6) as r:
            data = json.loads(r.read().decode("utf-8"))
        latest = str(data.get("version", ""))
        if not latest:
            return {
                "enabled": True,
                "current": current_version,
                "available": False,
                "error": "manifest 缺少 version 字段",
            }
        available = parse_version(latest) > parse_version(current_version)
        return {
            "enabled": True,
            "current": current_version,
            "latest": latest,
            "available": available,
            "url": data.get("url"),
            "notes": data.get("notes"),
        }
    except Exception as e:  # 网络不可达等
        return {
            "enabled": True,
            "current": current_version,
            "available": False,
            "error": f"检查失败：{e}",
        }

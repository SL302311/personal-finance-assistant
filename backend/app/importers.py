"""九期：导入解析器 — CSV / 支付宝 / 微信 / 银行流水文本 → 候选账单"""
import csv
import io
import re
from datetime import date, datetime

from . import crud, models, schemas

# 候选账单字段
Candidate = dict[str, str | float | None]


def parse_file(file_text: str, filename: str = "") -> list[Candidate]:
    """自动检测格式并解析"""
    text = file_text.strip()
    if not text:
        return []
    if filename.lower().endswith(".csv") or text.startswith("日期,类型,金额") or text.startswith("日期,交易"):
        return parse_csv(text)
    if "支付宝" in text[:200]:
        return parse_alipay(text)
    if "微信" in text[:200]:
        return parse_wechat(text)
    # 通用兜底：尝试 CSV
    return parse_csv(text)


def _safe_float(v: str) -> float | None:
    try:
        return round(float(v.strip().replace(",", "").replace("¥", "").replace("￥", "")), 2)
    except (ValueError, AttributeError):
        return None


def _safe_date(v: str) -> str | None:
    """尝试多种日期格式，返回 YYYY-MM-DD"""
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(v.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _determine_type(amount_str: str) -> str:
    """根据金额字符判断收支"""
    if "收入" in amount_str or amount_str.startswith("+"):
        return "收入"
    if "支出" in amount_str or amount_str.startswith("-"):
        return "支出"
    return "支出"


def _clean_amount(val: str, row_type: str = "") -> float | None:
    """解析金额（可能带正负号/元字）。负数表示支出。"""
    cleaned = val.replace("¥", "").replace("￥", "").replace("元", "").replace(",", "").strip()
    negative = cleaned.startswith("-")
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    elif cleaned.startswith("-"):
        cleaned = cleaned[1:]
    raw = _safe_float(cleaned)
    if raw is None or raw == 0:
        return None
    # 负数金额反转：绝对值始终为正，由 type 决定收支方向
    return -raw if negative else raw


# ---------- CSV ----------

def parse_csv(text: str) -> list[Candidate]:
    candidates: list[Candidate] = []
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        date_val = _safe_date(row.get("日期", "") or row.get("交易时间", "") or row.get("date", ""))
        if not date_val:
            continue
        type_val = row.get("类型", "") or row.get("收/支", "") or row.get("type", "")
        raw_amount = _safe_float(row.get("金额", "") or row.get("金额(元)", "") or row.get("amount", ""))
        if raw_amount is None:
            # 尝试 _clean_amount（支持负数）
            raw_amount = _clean_amount(row.get("金额", "") or row.get("金额(元)", "") or row.get("amount", ""), type_val)
        if raw_amount is None or raw_amount == 0:
            continue
        # 负数金额 → 支出，取绝对值
        if raw_amount < 0:
            type_val = "支出"
            amount = -raw_amount
        else:
            amount = raw_amount
        if type_val not in ("收入", "支出"):
            type_val = "支出" if raw_amount < 0 else _determine_type(type_val)
        candidates.append({
            "date": date_val,
            "type": type_val,
            "amount": amount,
            "category": row.get("分类", "") or row.get("交易分类", "") or row.get("category", "") or "其他",
            "note": row.get("备注", "") or row.get("商品说明", "") or row.get("商品", "") or row.get("note", ""),
            "account_name": row.get("账户", "") or row.get("支付方式", "") or "",
        })
    return candidates


# ---------- 支付宝 ----------

# 支付宝流水常见列顺序：交易时间,交易分类,交易对方,商品说明,收/支,金额,支付方式,交易状态
ALIPAY_HEADER_RE = re.compile(r"交易时间.*交易分类.*交易对方.*商品说明.*收/支.*金额")

def parse_alipay(text: str) -> list[Candidate]:
    candidates: list[Candidate] = []
    lines = text.split("\n")
    started = False
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if "交易时间,交易分类" in line and "金额" in line:
            started = True
            continue
        if not started:
            continue
        if "------------------" in line or line.startswith("---"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 6:
            continue
        date_val = _safe_date(parts[0])
        if not date_val:
            continue
        type_str = parts[4] if len(parts) > 4 else ""
        amount = _clean_amount(parts[5], type_str) if len(parts) > 5 else None
        if amount is None or amount <= 0:
            continue
        type_val = "收入" if "收入" in type_str else "支出"
        candidates.append({
            "date": date_val,
            "type": type_val,
            "amount": amount,
            "category": parts[1] if len(parts) > 1 else "其他",
            "note": parts[3] if len(parts) > 3 else (parts[2] if len(parts) > 2 else ""),
            "account_name": parts[6] if len(parts) > 6 else "",
        })
    return candidates


# ---------- 微信 ----------

WECHAT_HEADER_RE = re.compile(r"微信支付账单|微信.*交易时间.*交易类型.*交易对方.*商品.*收/支")

def parse_wechat(text: str) -> list[Candidate]:
    candidates: list[Candidate] = []
    lines = text.split("\n")
    started = False
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if "交易时间,交易类型" in line and "金额" in line:
            started = True
            continue
        if not started:
            continue
        if "------------------" in line:
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 6:
            continue
        date_val = _safe_date(parts[0])
        if not date_val:
            continue
        type_str = parts[4] if len(parts) > 4 else ""
        amount = _clean_amount(parts[5], type_str) if len(parts) > 5 else None
        if amount is None or amount <= 0:
            continue
        type_val = "收入" if "收入" in type_str else "支出"
        candidates.append({
            "date": date_val,
            "type": type_val,
            "amount": amount,
            "category": parts[1] if len(parts) > 1 else "其他",
            "note": parts[3] if len(parts) > 3 else (parts[2] if len(parts) > 2 else ""),
            "account_name": parts[6] if len(parts) > 6 else "",
        })
    return candidates


# ---------- 分类建议 ----------

def suggest_classification(candidate: Candidate, db_session=None) -> dict:
    """为候选账单给出分类/账户/类型建议"""
    cat, acct, typ = candidate.get("category", ""), candidate.get("account_name", ""), candidate.get("type", "支出")
    # 基于关键词的简单分类
    note = str(candidate.get("note", "") or "")
    combined = f"{cat} {note}"
    if "餐饮" in combined or "餐" in combined or "饭" in combined or "食" in combined or "麦当劳" in combined or "美团" in combined:
        suggested_cat = "餐饮"
    elif "交通" in combined or "地铁" in combined or "公交" in combined or "滴滴" in combined or "打车" in combined or "加油" in combined or "充电" in combined:
        suggested_cat = "交通"
    elif "购物" in combined or "超市" in combined or "淘宝" in combined or "京东" in combined or "拼多多" in combined or "买" in combined:
        suggested_cat = "购物"
    elif "娱乐" in combined or "电影" in combined or "游戏" in combined or "视频" in combined or "音乐" in combined:
        suggested_cat = "娱乐"
    elif "工资" in combined or "薪资" in combined or "薪" in combined or "收入" in combined:
        suggested_cat = "工资"
    else:
        suggested_cat = "其他"

    return {
        "category": suggested_cat,
        "type": typ or "支出",
        "confidence": "high" if suggested_cat != "其他" else "low",
    }


def classify_candidates(candidates: list[Candidate]) -> list[dict]:
    """为全部候选账单添加分类建议"""
    return [{**c, **suggest_classification(c)} for c in candidates]

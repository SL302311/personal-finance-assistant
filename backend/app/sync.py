"""十期修复：Sync Package v2 — UUID 关联 + 安全合并

v1（九期）：导出含整数 account_id，导入时数字 ID 可能错配。
v2（十期）：所有关联字段使用 uuid 表达（account_uuid），
  导入时先建 uuid→本地 ID 映射，再写入正确本地 ID。
  同时剥离远端 id 避免主键冲突。

导出：version=2，按 uuid + timestamps 输出。
导入：按 uuid 合并，updated_at 较新者胜，deleted_at 软删除。
"""
import datetime
import uuid as uuid_lib

from sqlalchemy.orm import Session

from . import models, schemas

SYNC_VERSION = 2


def export_package(db: Session, device_id: str | None = None) -> dict:
    """导出完整同步包（v2：含 uuid 关联字段）"""
    accounts = db.query(models.Account).all()
    bills = db.query(models.Bill).all()
    transfers = db.query(models.Transfer).all()
    rules = db.query(models.RecurringRule).all()
    templates = db.query(models.BillTemplate).all()
    categories = db.query(models.Category).all()

    account_uuids = {a.id: a.uuid for a in accounts}
    template_uuids = {t.id: t.uuid for t in templates}

    return {
        "version": SYNC_VERSION,
        "exported_at": datetime.datetime.now().isoformat(),
        "device_id": device_id or "",
        "accounts": [_dump_account(a) for a in accounts],
        "bills": [_dump_bill(b, account_uuids, template_uuids) for b in bills],
        "transfers": [_dump_transfer(t, account_uuids) for t in transfers],
        "recurring_rules": [_dump_rule(r, account_uuids) for r in rules],
        "templates": [_dump_template(t, account_uuids) for t in templates],
        "categories": [_dump_category(c) for c in categories],
    }


def _cvt(v):
    if v is None:
        return None
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()
    return v


def _account_uuid(aid: int | None, mapping: dict[int, str]) -> str | None:
    """本地 account_id → uuid，None 保持不变"""
    if aid is None:
        return None
    return mapping.get(aid)


def _dump_account(a: models.Account) -> dict:
    return {
        "id": a.id, "uuid": a.uuid,
        "name": a.name, "type": a.type,
        "opening_balance": float(a.opening_balance),
        "sort": a.sort, "active": a.active,
        "statement_day": a.statement_day, "payment_day": a.payment_day,
        "created_at": _cvt(a.created_at), "updated_at": _cvt(a.updated_at),
        "deleted_at": _cvt(a.deleted_at),
    }


def _dump_bill(b: models.Bill, amap: dict[int, str], tmap: dict[int, str]) -> dict:
    return {
        "id": b.id, "uuid": b.uuid,
        "date": b.date.isoformat(), "type": b.type,
        "amount": float(b.amount), "category": b.category,
        "note": b.note,
        "account_id": b.account_id, "account_uuid": _account_uuid(b.account_id, amap),
        "reviewed": b.reviewed, "source": b.source,
        "template_id": b.template_id, "template_uuid": _account_uuid(b.template_id, tmap) if b.template_id else None,
        "created_at": _cvt(b.created_at), "updated_at": _cvt(b.updated_at),
        "deleted_at": _cvt(b.deleted_at),
    }


def _dump_transfer(t: models.Transfer, amap: dict[int, str]) -> dict:
    return {
        "id": t.id, "uuid": t.uuid,
        "date": t.date.isoformat(),
        "from_account_id": t.from_account_id,
        "from_account_uuid": _account_uuid(t.from_account_id, amap),
        "to_account_id": t.to_account_id,
        "to_account_uuid": _account_uuid(t.to_account_id, amap),
        "amount": float(t.amount), "note": t.note,
        "created_at": _cvt(t.created_at), "updated_at": _cvt(t.updated_at),
        "deleted_at": _cvt(t.deleted_at),
    }


def _dump_rule(r: models.RecurringRule, amap: dict[int, str]) -> dict:
    return {
        "id": r.id, "uuid": r.uuid,
        "name": r.name, "type": r.type,
        "amount": float(r.amount), "category": r.category,
        "account_id": r.account_id, "account_uuid": _account_uuid(r.account_id, amap),
        "frequency": r.frequency, "interval_days": r.interval_days,
        "next_date": r.next_date.isoformat(),
        "active": r.active, "last_generated": _cvt(r.last_generated),
        "created_at": _cvt(r.created_at), "updated_at": _cvt(r.updated_at),
        "deleted_at": _cvt(r.deleted_at),
    }


def _dump_template(t: models.BillTemplate, amap: dict[int, str]) -> dict:
    return {
        "id": t.id, "uuid": t.uuid,
        "name": t.name, "type": t.type,
        "amount": float(t.amount), "category": t.category,
        "account_id": t.account_id, "account_uuid": _account_uuid(t.account_id, amap),
        "note": t.note, "sort": t.sort, "active": t.active,
        "created_at": _cvt(t.created_at), "updated_at": _cvt(t.updated_at),
        "deleted_at": _cvt(t.deleted_at),
    }


def _dump_category(c: models.Category) -> dict:
    return {
        "id": c.id, "uuid": c.uuid, "name": c.name, "type": c.type,
        "icon": c.icon, "sort": c.sort,
        "active": c.active, "builtin": c.builtin,
    }


# ---------- v2 导入（含 uuid 映射）----------

def _build_uuid_map(db) -> dict[str, int]:
    """uuid → 本地 account_id 映射，用于导入时重写关联字段"""
    accounts = db.query(models.Account).all()
    return {a.uuid: a.id for a in accounts if a.uuid}


def _resolve_uuid(m: dict[str, int], uuid: str | None) -> int | None:
    """uuid → 本地 account_id，找不到则返回 None（由调用方处理）"""
    if not uuid:
        return None
    return m.get(uuid)


def import_package(db: Session, pkg: dict) -> dict:
    """导入同步包（v2 / v1 兼容），返回统计"""
    stats: dict[str, int] = {"imported": 0, "updated": 0, "skipped": 0}
    now = datetime.datetime.now()

    # 检测版本：v1 没有 account_uuid 字段 → 直接走旧路径
    is_v1 = pkg.get("version", 2) == 1

    if is_v1:
        _merge_accounts(db, pkg.get("accounts", []), stats, now, strip_id=False)
        for item in pkg.get("bills", []):
            _merge_one(db, models.Bill, item, stats, now, strip_id=False)
        for item in pkg.get("transfers", []):
            _merge_one(db, models.Transfer, item, stats, now, strip_id=False)
        for item in pkg.get("recurring_rules", []):
            _merge_one(db, models.RecurringRule, item, stats, now, strip_id=False)
        for item in pkg.get("templates", []):
            _merge_one(db, models.BillTemplate, item, stats, now, strip_id=False)
    else:
        # v2：先导入 accounts 和 templates 建 uuid_map，再重写其余表关联字段
        uuid_map = _merge_accounts(db, pkg.get("accounts", []), stats, now, strip_id=True)
        tmap = _merge_templates_v2(db, pkg.get("templates", []), stats, now, uuid_map)
        _merge_bills_v2(db, pkg.get("bills", []), stats, now, uuid_map, tmap)
        _merge_transfers_v2(db, pkg.get("transfers", []), stats, now, uuid_map)
        _merge_rules_v2(db, pkg.get("recurring_rules", []), stats, now, uuid_map)

    db.commit()
    return stats


def _merge_accounts(db, items, stats, now, strip_id=False) -> dict[str, int]:
    """导入账户列表，返回 uuid→id 映射"""
    for item in items:
        _merge_one(db, models.Account, item, stats, now, strip_id=strip_id)
    db.flush()
    return _build_uuid_map(db)


# ---------- 关联字段重写辅助 ----------

def _rewrite_account_ref(item: dict, uuid_map: dict[str, int], keys: list[str]) -> None:
    """把 account_uuid / from_account_uuid / to_account_uuid 重写为本地 account_id"""
    for uuid_key, id_key in [(k, k.replace("_uuid", "_id")) for k in keys]:
        pkg_uuid = item.get(uuid_key)
        local_id = _resolve_uuid(uuid_map, pkg_uuid)
        if local_id is not None:
            item[id_key] = local_id


def _rewrite_uuid_ref(
    item: dict,
    ref_map: dict[str, int],
    uuid_key: str,
    id_key: str,
    *,
    required: bool,
) -> bool:
    """v2 只信任 uuid 关联；远端数字 id 先剥离，无法解析则由调用方跳过。"""
    pkg_uuid = item.get(uuid_key)
    item.pop(id_key, None)
    if pkg_uuid:
        local_id = _resolve_uuid(ref_map, pkg_uuid)
        if local_id is None:
            return False
        item[id_key] = local_id
        return True
    if required:
        return False
    item[id_key] = None
    return True


def _merge_bills_v2(db, items, stats, now, uuid_map, tmap: dict[str, int] | None = None):
    for raw in items:
        item = dict(raw)
        if not _rewrite_uuid_ref(item, uuid_map, "account_uuid", "account_id", required=False):
            stats["skipped"] += 1
            continue
        if not _rewrite_uuid_ref(item, tmap or {}, "template_uuid", "template_id", required=False):
            stats["skipped"] += 1
            continue
        _merge_one(db, models.Bill, item, stats, now, strip_id=True)


def _merge_transfers_v2(db, items, stats, now, uuid_map):
    for raw in items:
        item = dict(raw)
        if not _rewrite_uuid_ref(item, uuid_map, "from_account_uuid", "from_account_id", required=True):
            stats["skipped"] += 1
            continue
        if not _rewrite_uuid_ref(item, uuid_map, "to_account_uuid", "to_account_id", required=True):
            stats["skipped"] += 1
            continue
        _merge_one(db, models.Transfer, item, stats, now, strip_id=True)


def _merge_rules_v2(db, items, stats, now, uuid_map):
    for raw in items:
        item = dict(raw)
        if not _rewrite_uuid_ref(item, uuid_map, "account_uuid", "account_id", required=True):
            stats["skipped"] += 1
            continue
        _merge_one(db, models.RecurringRule, item, stats, now, strip_id=True)


def _build_template_uuid_map(db) -> dict[str, int]:
    templates = db.query(models.BillTemplate).all()
    return {t.uuid: t.id for t in templates if t.uuid}


def _merge_templates_v2(db, items, stats, now, uuid_map) -> dict[str, int]:
    for raw in items:
        item = dict(raw)
        if not _rewrite_uuid_ref(item, uuid_map, "account_uuid", "account_id", required=False):
            stats["skipped"] += 1
            continue
        _merge_one(db, models.BillTemplate, item, stats, now, strip_id=True)
    db.flush()
    return _build_template_uuid_map(db)


# ---------- 通用合并 ----------

def _ts(v: str | None) -> datetime.datetime:
    if not v:
        return datetime.datetime.fromtimestamp(0)
    try:
        return datetime.datetime.fromisoformat(v)
    except (ValueError, TypeError):
        return datetime.datetime.fromtimestamp(0)


def _date(v):
    if not isinstance(v, str):
        return v
    try:
        return datetime.date.fromisoformat(v)
    except ValueError:
        return v


def _merge_one(db: Session, model_cls, pkg_item: dict, stats: dict, now: datetime.datetime,
               strip_id: bool = False) -> None:
    """按 uuid 合并单条记录"""
    pkg_uuid = pkg_item.get("uuid")
    if not pkg_uuid:
        stats["skipped"] += 1
        return

    existing = db.query(model_cls).filter(
        model_cls.uuid == pkg_uuid
    ).first()

    if existing:
        pkg_ts = _ts(pkg_item.get("updated_at"))
        existing_ts = getattr(existing, "updated_at", None) or datetime.datetime.fromtimestamp(0)
        if isinstance(existing_ts, datetime.datetime):
            existing_ts_num = existing_ts.timestamp()
        else:
            existing_ts_num = 0
        if pkg_ts.timestamp() <= existing_ts_num:
            stats["skipped"] += 1
            return
        for key, val in pkg_item.items():
            if key in ("id", "uuid", "created_at", "updated_at", "account_uuid",
                       "from_account_uuid", "to_account_uuid", "template_uuid"):
                continue
            if key in ("created_at", "updated_at", "deleted_at") and isinstance(val, str):
                val = _ts(val)
            if key in ("date", "next_date", "last_generated") and isinstance(val, str):
                val = _date(val)
            if key == "deleted_at" and val == "null":
                val = None
            setattr(existing, key, val)
        existing.updated_at = now
        stats["updated"] += 1
    else:
        obj = model_cls()
        for key, val in pkg_item.items():
            key_skip = {"id", "uuid", "created_at", "updated_at", "account_uuid",
                        "from_account_uuid", "to_account_uuid", "template_uuid"}
            if strip_id:
                key_skip.add("id")
            if key in key_skip:
                continue
            if not hasattr(obj, key):
                continue
            if key in ("created_at", "updated_at", "deleted_at") and isinstance(val, str):
                val = _ts(val)
            if key in ("date", "next_date", "last_generated") and isinstance(val, str):
                val = _date(val)
            setattr(obj, key, val)
        obj.uuid = pkg_item.get("uuid", str(uuid_lib.uuid4()))
        if not obj.created_at:
            obj.created_at = now
        obj.updated_at = now
        db.add(obj)
        stats["imported"] += 1

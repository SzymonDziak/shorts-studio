#!/usr/bin/env python3
"""Shorts Studio — local-first short-form video pipeline, teleprompter, and AI activity studio.

Zero external dependencies (Python 3.9+ standard library only).
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import platform
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

ROOT = Path(__file__).resolve().parent
PUBLIC_DIR = ROOT / "public"
FONTS_DIR = PUBLIC_DIR / "fonts"

DATA_DIR = Path(os.environ.get("SHORTS_STUDIO_DATA_DIR", str(ROOT / "data"))).expanduser().resolve()
DB_PATH = DATA_DIR / "library.json"
ACTIVITY_PATH = DATA_DIR / "activity.json"
UPLOADS_DIR = DATA_DIR / "uploads"
QUEUE_PATH = DATA_DIR / "edit-queue.jsonl"

DEFAULT_REC_DIR = Path.home() / "Movies" / "Recordings"
if not DEFAULT_REC_DIR.exists():
    DEFAULT_REC_DIR = ROOT / "recordings"
RECORDINGS_DIR = Path(os.environ.get("SHORTS_STUDIO_RECORDINGS_DIR", str(DEFAULT_REC_DIR))).expanduser().resolve()
RENDERS_DIR = Path(os.environ.get("SHORTS_STUDIO_RENDERS_DIR", str(ROOT / "renders"))).expanduser().resolve()

HOST = os.environ.get("SHORTS_STUDIO_HOST", "127.0.0.1")
PORT = int(os.environ.get("SHORTS_STUDIO_PORT", "4769"))

DB_LOCK = threading.RLock()
ACTIVITY_LOCK = threading.RLock()

STATUS_LABELS = {
    "draft": "Draft",
    "ready_to_record": "To Record",
    "recorded": "Recorded",
    "editing": "Editing",
    "ready_to_post": "Ready",
    "posted": "Posted",
}

PLATFORM_LABELS = {
    "youtube": "YouTube Shorts",
    "instagram": "IG Reels",
    "tiktok": "TikTok",
    "linkedin": "LinkedIn",
    "x": "X / Twitter",
    "site_embed": "Site Embed",
}


def _flock(f, exclusive: bool):
    if fcntl is None:
        return
    try:
        fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
    except OSError:
        pass


def _allowed_media_roots() -> list[Path]:
    return [
        DATA_DIR.resolve(),
        RECORDINGS_DIR.resolve(),
        RENDERS_DIR.resolve(),
        PUBLIC_DIR.resolve(),
    ]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _norm_ts(iso: str | None) -> str:
    """Normalize ISO timestamp (including UTC 'Z'/'z' or tz offsets) to local naive YYYY-MM-DDTHH:MM:SS."""
    if not iso:
        return ""
    s = str(iso).strip()
    if not s:
        return ""
    try:
        norm = s[:-1] + "+00:00" if s.endswith(("Z", "z")) else s
        norm = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), norm)
        parsed = datetime.fromisoformat(norm)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone().replace(tzinfo=None)
        return parsed.isoformat(timespec="seconds")
    except Exception:
        return s


def _ev_seq(ev: dict) -> int:
    if isinstance(ev.get("seq"), int):
        return ev["seq"]
    eid = str(ev.get("id") or "")
    m = re.search(r"_(\d+)$", eid)
    return int(m.group(1)) if m else 0


def _atomic_write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=str(path.parent),
            prefix=f".{path.stem}.",
            suffix=".tmp",
            delete=False,
            encoding="utf-8",
        ) as f:
            tmp_name = f.name
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if tmp_name and os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        raise


def read_db() -> dict:
    with DB_LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not DB_PATH.exists():
            return {"version": 1, "updated_at": now_iso(), "scripts": []}
        with DB_PATH.open("r", encoding="utf-8") as f:
            _flock(f, exclusive=False)
            return json.load(f)


def write_db(db: dict):
    with DB_LOCK:
        db["updated_at"] = now_iso()
        _atomic_write_json(DB_PATH, db)


def append_queue(entry: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with QUEUE_PATH.open("a", encoding="utf-8") as f:
        _flock(f, exclusive=True)
        f.write(json.dumps({"at": now_iso(), **entry}, ensure_ascii=False) + "\n")


def _read_activity_unlocked() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not ACTIVITY_PATH.exists():
        return {"version": 1, "updated_at": now_iso(), "events": {}, "snapshots": {}}
    try:
        with ACTIVITY_PATH.open("r", encoding="utf-8") as f:
            _flock(f, exclusive=False)
            d = json.load(f)
            if not isinstance(d, dict) or not isinstance(d.get("events", {}), dict) or not isinstance(d.get("snapshots", {}), dict):
                raise ValueError("Invalid activity store schema")
            d.setdefault("events", {})
            d.setdefault("snapshots", {})
            return d
    except Exception as exc:
        try:
            backup = ACTIVITY_PATH.with_name(f"activity.json.corrupt.{int(time.time())}")
            shutil.copy2(ACTIVITY_PATH, backup)
            print(f"[WARN] activity.json unreadable ({exc}); backed up to {backup.name}", flush=True)
        except Exception:
            pass
        return {"version": 1, "updated_at": now_iso(), "events": {}, "snapshots": {}}


def _write_activity_unlocked(store: dict):
    store["updated_at"] = now_iso()
    _atomic_write_json(ACTIVITY_PATH, store)


def _edited_key(ev: dict) -> str:
    return "|".join([
        str(ev.get("path") or ev.get("filename") or ""),
        str(ev.get("linked_at") or ""),
        str(ev.get("style") or ""),
        str(ev.get("duration_s") or ""),
        str(ev.get("gate_status") or ""),
        str(ev.get("size_mb") or ""),
    ])


def _make_snapshot(s: dict) -> dict:
    rv = s.get("raw_video") or {}
    return {
        "status": s.get("status") or "ready_to_record",
        "style": s.get("style") or "onyx",
        "raw_path": rv.get("path") or None,
        "raw_attached_at": rv.get("attached_at") or None,
        "edited_keys": [_edited_key(e) for e in (s.get("edited_videos") or [])],
        "platforms": dict(s.get("platforms") or {}),
        "notes": s.get("notes") or "",
        "updated_at": s.get("updated_at") or "",
    }


def _read_queue_by_script() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    if not QUEUE_PATH.is_file():
        return out
    try:
        for line in QUEUE_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                sid = row.get("script_id")
                if sid:
                    out.setdefault(sid, []).append(row)
            except Exception:
                pass
    except Exception:
        pass
    return out


def _mk_event(
    at: str,
    ev_type: str,
    summary: str,
    *,
    actor: str = "system",
    detail: str = "",
    from_status: str | None = None,
    to_status: str | None = None,
    source: str = "api",
    seq: int = 0,
) -> dict:
    return {
        "id": f"{ev_type}_{re.sub(r'[^0-9]', '', at or '')}_{seq}",
        "seq": seq,
        "at": at or now_iso(),
        "type": ev_type,
        "actor": actor,
        "from_status": from_status,
        "to_status": to_status,
        "summary": summary,
        "detail": detail,
        "source": source,
    }


def _backfill_script_events(s: dict, queue_rows: list[dict]) -> list[dict]:
    events: list[dict] = []
    seq = 0
    created_at = s.get("created_at") or s.get("updated_at") or now_iso()
    cur_status = s.get("status") or "ready_to_record"
    initial_status = "draft" if cur_status == "draft" else "ready_to_record"
    seq += 1
    events.append(_mk_event(
        created_at,
        "created",
        f"Added as {STATUS_LABELS.get(initial_status, initial_status)}",
        actor="system",
        to_status=initial_status,
        detail=s.get("series") or "",
        source="backfill",
        seq=seq,
    ))

    rv = s.get("raw_video") or {}
    recorded_at = s.get("recorded_at")
    if not recorded_at and rv.get("path"):
        recorded_at = rv.get("attached_at") or s.get("updated_at") or created_at
    if recorded_at:
        seq += 1
        events.append(_mk_event(
            recorded_at,
            "status_changed",
            "Status → Recorded",
            actor="you",
            from_status=initial_status,
            to_status="recorded",
            source="backfill",
            seq=seq,
        ))

    seen_raw: set[tuple[str, str]] = set()
    if rv.get("path"):
        rat = rv.get("attached_at") or recorded_at or s.get("updated_at") or created_at
        fname = rv.get("filename") or Path(rv["path"]).name
        seen_raw.add((rat, fname))
        seq += 1
        sz = f" ({rv['size_mb']} MB)" if rv.get("size_mb") else ""
        events.append(_mk_event(
            rat,
            "raw_attached",
            "Raw take attached",
            actor="you",
            detail=f"{fname}{sz}",
            source="backfill",
            seq=seq,
        ))

    for qr in queue_rows:
        qat = qr.get("at")
        qpath = qr.get("raw_path") or ""
        qname = Path(qpath).name if qpath else ""
        if qat and qname and (qat, qname) not in seen_raw:
            seen_raw.add((qat, qname))
            seq += 1
            lbl = "Raw take uploaded" if qr.get("event") == "raw_uploaded" else "Raw take attached"
            events.append(_mk_event(
                qat,
                "raw_attached",
                lbl,
                actor="you",
                detail=qname,
                source="edit_queue",
                seq=seq,
            ))

    edits = list(s.get("edited_videos") or [])
    latest_edit_at = ""
    for ev in reversed(edits):
        eat = ev.get("linked_at")
        if not eat and ev.get("path") and Path(ev["path"]).is_file():
            eat = datetime.fromtimestamp(Path(ev["path"]).stat().st_mtime).isoformat(timespec="seconds")
        eat = eat or s.get("updated_at") or created_at
        if _norm_ts(eat) > _norm_ts(latest_edit_at):
            latest_edit_at = eat
        fname = ev.get("filename") or (Path(ev["path"]).name if ev.get("path") else "Edited cut")
        bits = [fname]
        if ev.get("style"):
            bits.append(str(ev["style"]))
        if ev.get("gate_status"):
            bits.append(str(ev["gate_status"]))
        seq += 1
        events.append(_mk_event(
            eat,
            "edited_updated",
            "AI updated edited video",
            actor="ai",
            detail=" · ".join(bits),
            source="backfill",
            seq=seq,
        ))

    if cur_status == "ready_to_post":
        ready_at = latest_edit_at or s.get("updated_at") or created_at
        seq += 1
        events.append(_mk_event(
            ready_at,
            "status_changed",
            "Status → Ready",
            actor="ai" if latest_edit_at else "system",
            from_status="recorded" if recorded_at else initial_status,
            to_status="ready_to_post",
            source="backfill",
            seq=seq,
        ))
    elif cur_status == "posted":
        if latest_edit_at:
            seq += 1
            events.append(_mk_event(
                latest_edit_at,
                "status_changed",
                "Status → Ready",
                actor="ai",
                from_status="recorded" if recorded_at else initial_status,
                to_status="ready_to_post",
                source="backfill",
                seq=seq,
            ))
        st_at = s.get("posted_at") or s.get("updated_at") or created_at
        for pk, plbl in PLATFORM_LABELS.items():
            if (s.get("platforms") or {}).get(pk):
                seq += 1
                events.append(_mk_event(
                    st_at,
                    "platform_updated",
                    f"{plbl} → Live",
                    actor="you",
                    detail=pk,
                    source="backfill",
                    seq=seq,
                ))
        seq += 1
        events.append(_mk_event(
            st_at,
            "status_changed",
            "Status → Posted",
            actor="you",
            from_status="ready_to_post" if latest_edit_at else ("recorded" if recorded_at else initial_status),
            to_status="posted",
            source="backfill",
            seq=seq,
        ))
    elif cur_status == "editing":
        st_at = s.get("updated_at") or created_at
        seq += 1
        events.append(_mk_event(
            st_at,
            "status_changed",
            "Status → Editing",
            actor="ai",
            from_status="recorded" if recorded_at else initial_status,
            to_status="editing",
            source="backfill",
            seq=seq,
        ))
    elif cur_status == "ready_to_record" and (recorded_at or latest_edit_at):
        reset_at = s.get("updated_at") or ""
        prior_max = max((_norm_ts(x) for x in (recorded_at, latest_edit_at) if x), default="")
        if reset_at and _norm_ts(reset_at) > prior_max:
            seq += 1
            events.append(_mk_event(
                reset_at,
                "status_changed",
                "Status → To Record",
                actor="system",
                from_status="ready_to_post" if latest_edit_at else "recorded",
                to_status="ready_to_record",
                detail="Re-queued to record",
                source="backfill",
                seq=seq,
            ))

    upd_at = s.get("updated_at") or ""
    max_ev_norm = max((_norm_ts(e.get("at")) for e in events), default="")
    if upd_at and _norm_ts(upd_at) > max_ev_norm:
        seq += 1
        events.append(_mk_event(
            upd_at,
            "script_edited",
            "Record updated",
            actor="system",
            source="backfill",
            seq=seq,
        ))

    return events


def _diff_external_changes(s: dict, snap: dict, seq_start: int) -> list[dict]:
    new_evs: list[dict] = []
    seq = seq_start
    fallback_at = s.get("updated_at") or now_iso()
    ext_ts = fallback_at if _norm_ts(fallback_at) > _norm_ts(snap.get("updated_at")) else now_iso()

    old_edit_keys = set(snap.get("edited_keys") or [])
    latest_new_edit_at = ""
    for ev in reversed(list(s.get("edited_videos") or [])):
        ek = _edited_key(ev)
        if ek not in old_edit_keys:
            eat = ev.get("linked_at")
            if not eat and ev.get("path") and Path(ev["path"]).is_file():
                eat = datetime.fromtimestamp(Path(ev["path"]).stat().st_mtime).isoformat(timespec="seconds")
            eat = eat or now_iso()
            if _norm_ts(eat) > _norm_ts(latest_new_edit_at):
                latest_new_edit_at = eat
            fname = ev.get("filename") or (Path(ev["path"]).name if ev.get("path") else "Edited cut")
            bits = [fname]
            if ev.get("style"):
                bits.append(str(ev["style"]))
            if ev.get("gate_status"):
                bits.append(str(ev["gate_status"]))
            seq += 1
            new_evs.append(_mk_event(
                eat,
                "edited_updated",
                "AI updated edited video",
                actor="ai",
                detail=" · ".join(bits),
                source="external_sync",
                seq=seq,
            ))

    old_status = snap.get("status")
    cur_status = s.get("status") or "ready_to_record"
    if old_status and cur_status != old_status:
        seq += 1
        if cur_status == "ready_to_post" and latest_new_edit_at:
            ev_at = latest_new_edit_at
        elif _norm_ts(fallback_at) > _norm_ts(snap.get("updated_at")):
            ev_at = fallback_at
        else:
            ev_at = now_iso()
        new_evs.append(_mk_event(
            ev_at,
            "status_changed",
            f"Status → {STATUS_LABELS.get(cur_status, cur_status)}",
            actor="ai",
            from_status=old_status,
            to_status=cur_status,
            detail="",
            source="external_sync",
            seq=seq,
        ))

    rv = s.get("raw_video") or {}
    cur_raw = rv.get("path") or None
    old_raw = snap.get("raw_path")
    if cur_raw != old_raw:
        seq += 1
        if cur_raw:
            rat = rv.get("attached_at") or now_iso()
            fname = rv.get("filename") or Path(cur_raw).name
            new_evs.append(_mk_event(
                rat,
                "raw_attached",
                "Raw take attached",
                actor="ai",
                detail=fname,
                source="external_sync",
                seq=seq,
            ))
        else:
            new_evs.append(_mk_event(
                ext_ts,
                "raw_detached",
                "Raw take detached",
                actor="ai",
                detail=Path(old_raw).name if old_raw else "",
                source="external_sync",
                seq=seq,
            ))
    elif cur_raw and rv.get("attached_at") and rv.get("attached_at") != snap.get("raw_attached_at"):
        seq += 1
        fname = rv.get("filename") or Path(cur_raw).name
        new_evs.append(_mk_event(
            rv.get("attached_at") or ext_ts,
            "raw_attached",
            "Raw take re-attached",
            actor="ai",
            detail=fname,
            source="external_sync",
            seq=seq,
        ))

    old_plats = snap.get("platforms") or {}
    cur_plats = s.get("platforms") or {}
    for pk, plbl in PLATFORM_LABELS.items():
        if bool(cur_plats.get(pk)) != bool(old_plats.get(pk)):
            seq += 1
            state_txt = "Live" if cur_plats.get(pk) else "Off"
            new_evs.append(_mk_event(
                ext_ts,
                "platform_updated",
                f"{plbl} → {state_txt}",
                actor="ai",
                detail=pk,
                source="external_sync",
                seq=seq,
            ))

    if (s.get("style") or "onyx") != (snap.get("style") or "onyx"):
        seq += 1
        new_evs.append(_mk_event(
            ext_ts,
            "script_edited",
            f"Style → {(s.get('style') or 'onyx').title()}",
            actor="ai",
            source="external_sync",
            seq=seq,
        ))

    if (s.get("notes") or "") != (snap.get("notes") or ""):
        seq += 1
        new_evs.append(_mk_event(
            ext_ts,
            "script_edited",
            "Notes updated",
            actor="ai",
            detail=(s.get("notes") or "")[:140],
            source="external_sync",
            seq=seq,
        ))

    if not new_evs and s.get("updated_at") and _norm_ts(s.get("updated_at")) > _norm_ts(snap.get("updated_at")):
        seq += 1
        new_evs.append(_mk_event(
            s["updated_at"],
            "script_edited",
            "Record updated",
            actor="ai",
            source="external_sync",
            seq=seq,
        ))

    return new_evs


def enrich_script(s: dict, raw_events: list[dict]) -> dict:
    indexed = list(enumerate(raw_events))
    indexed.sort(key=lambda pair: (_norm_ts(pair[1].get("at")), _ev_seq(pair[1]), pair[0]), reverse=True)
    sorted_events = [pair[1] for pair in indexed]

    status_timestamps: dict[str, str | None] = {k: None for k in STATUS_LABELS}
    latest_edit_at: str | None = None
    last_status_change_at: str | None = None

    for ev in sorted_events:
        at = ev.get("at")
        if not at:
            continue
        to_st = ev.get("to_status")
        if to_st in status_timestamps and not status_timestamps[to_st]:
            status_timestamps[to_st] = at
        if ev.get("type") in ("status_changed", "created") and not last_status_change_at:
            last_status_change_at = at
        if ev.get("type") == "edited_updated" and not latest_edit_at:
            latest_edit_at = at

    if not status_timestamps["recorded"] and s.get("recorded_at"):
        status_timestamps["recorded"] = s["recorded_at"]
    if not status_timestamps["recorded"] and (s.get("raw_video") or {}).get("attached_at"):
        status_timestamps["recorded"] = (s.get("raw_video") or {}).get("attached_at")
    if not status_timestamps["ready_to_record"] and s.get("created_at") and s.get("status") != "draft":
        status_timestamps["ready_to_record"] = s["created_at"]
    for ev in s.get("edited_videos") or []:
        lat = ev.get("linked_at")
        if lat and (not latest_edit_at or _norm_ts(lat) > _norm_ts(latest_edit_at)):
            latest_edit_at = lat

    candidates = [
        s.get("last_updated_at"),
        s.get("updated_at"),
        s.get("created_at"),
        s.get("recorded_at"),
        (s.get("raw_video") or {}).get("attached_at"),
        latest_edit_at,
        sorted_events[0].get("at") if sorted_events else None,
    ]
    valid_cands = [c for c in candidates if c]
    master_ts = max(valid_cands, key=_norm_ts) if valid_cands else now_iso()

    s["activity_log"] = sorted_events
    s["status_timestamps"] = status_timestamps
    s["latest_edit_at"] = latest_edit_at
    s["last_status_change_at"] = last_status_change_at or master_ts
    s["last_updated_at"] = master_ts
    s["last_activity"] = sorted_events[0] if sorted_events else None
    return s


def _reconcile_single_unlocked(store: dict, s: dict, queue_by_sid: dict[str, list[dict]] | None = None) -> bool:
    sid = s.get("id")
    if not sid:
        return False
    events_map: dict[str, list[dict]] = store["events"]
    snaps_map: dict[str, dict] = store["snapshots"]
    if sid not in snaps_map:
        if queue_by_sid is None:
            queue_by_sid = _read_queue_by_script()
        backfilled = _backfill_script_events(s, queue_by_sid.get(sid, []))
        existing = events_map.get(sid) or []
        events_map[sid] = existing + backfilled if existing else backfilled
        snaps_map[sid] = _make_snapshot(s)
        return True
    cur_snap = _make_snapshot(s)
    old_snap = snaps_map[sid]
    if cur_snap != old_snap:
        evs = events_map.setdefault(sid, [])
        base_seq = max((_ev_seq(e) for e in evs), default=len(evs))
        diffs = _diff_external_changes(s, old_snap, base_seq)
        if diffs:
            evs.extend(diffs)
        snaps_map[sid] = cur_snap
        return True
    return False


def reconcile_and_enrich_db(db: dict) -> dict:
    with DB_LOCK, ACTIVITY_LOCK:
        store = _read_activity_unlocked()
        events_map: dict[str, list[dict]] = store["events"]
        queue_by_sid: dict[str, list[dict]] | None = None
        dirty = False

        for s in db.get("scripts", []):
            sid = s.get("id")
            if not sid:
                continue
            if sid not in store["snapshots"] and queue_by_sid is None:
                queue_by_sid = _read_queue_by_script()
            if _reconcile_single_unlocked(store, s, queue_by_sid):
                dirty = True
            enrich_script(s, events_map.get(sid, []))

        if dirty:
            _write_activity_unlocked(store)
    return db


def _commit_script_events_unlocked(store: dict, s: dict, new_events: list[dict], *, is_new: bool = False, pre_dirty: bool = False) -> dict:
    sid = s["id"]
    events_map = store["events"]
    snaps_map = store["snapshots"]
    if is_new:
        events_map[sid] = []
    evs = events_map.setdefault(sid, [])
    base_seq = max((_ev_seq(e) for e in evs), default=len(evs))
    for idx, ev in enumerate(new_events, start=1):
        seq = base_seq + idx
        ev = dict(ev)
        ev["seq"] = seq
        ev["id"] = f"{ev['type']}_{re.sub(r'[^0-9]', '', ev.get('at') or '')}_{seq}"
        evs.append(ev)
    new_snap = _make_snapshot(s)
    changed = pre_dirty or bool(new_events) or snaps_map.get(sid) != new_snap
    snaps_map[sid] = new_snap
    if changed:
        _write_activity_unlocked(store)
    return enrich_script(s, evs)


def is_allowed_path(p: Path) -> bool:
    try:
        rp = p.expanduser().resolve()
    except Exception:
        return False
    return any(rp == r or r in rp.parents for r in _allowed_media_roots())


def list_recent_recordings(limit: int = 40) -> dict:
    db = read_db()
    attached_map = {}
    for s in db.get("scripts", []):
        rf = (s.get("raw_video") or {}).get("path")
        if rf:
            attached_map[Path(rf).name] = s["id"]
    items = []
    if RECORDINGS_DIR.exists():
        try:
            for p in RECORDINGS_DIR.iterdir():
                if not p.is_file() or p.suffix.lower() not in (".mov", ".mp4", ".mkv", ".m4v"):
                    continue
                st = p.stat()
                items.append({
                    "name": p.name,
                    "path": str(p),
                    "size_mb": round(st.st_size / (1024 * 1024), 1),
                    "mtime": st.st_mtime,
                    "modified": datetime.fromtimestamp(st.st_mtime).strftime("%b %d · %I:%M %p"),
                    "attached_to": attached_map.get(p.name),
                })
        except PermissionError:
            return {"error": "permission_denied", "dir": str(RECORDINGS_DIR), "items": []}
    items.sort(key=lambda x: x["mtime"], reverse=True)
    return {"error": None, "dir": str(RECORDINGS_DIR), "items": items[:limit]}


def safe_filename(name: str) -> str:
    base = Path(name).name
    return re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip() or f"upload_{int(time.time())}.mov"


def reveal_path(p: Path):
    sysname = platform.system()
    if sysname == "Darwin":
        subprocess.Popen(["open", "-R", str(p)])
    elif sysname == "Windows":
        subprocess.Popen(["explorer", "/select,", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p.parent)])


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, obj, code: int = 200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_bytes(self, data: bytes, ctype: str, cache: str = "no-store", code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(data)

    def read_json_body(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self.send_bytes((PUBLIC_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
            return

        if path in ("/styles", "/styles.html"):
            self.send_bytes((PUBLIC_DIR / "styles.html").read_bytes(), "text/html; charset=utf-8")
            return

        if path == "/twenty.css":
            self.send_bytes((PUBLIC_DIR / "twenty.css").read_bytes(), "text/css; charset=utf-8")
            return

        if path.startswith("/fonts/"):
            rel = path[len("/fonts/"):]
            if "/" in rel or "\\" in rel or ".." in rel:
                self.send_json({"error": "forbidden"}, 403)
                return
            f = FONTS_DIR / rel
            if not f.is_file():
                self.send_json({"error": "not found"}, 404)
                return
            ctype = "font/woff2" if f.suffix.lower() == ".woff2" else "font/ttf"
            self.send_bytes(f.read_bytes(), ctype, cache="public, max-age=86400")
            return

        if path == "/api/health":
            self.send_json({
                "ok": True,
                "port": PORT,
                "db": str(DB_PATH),
                "recordings_dir": str(RECORDINGS_DIR),
            })
            return

        if path == "/api/library":
            with DB_LOCK:
                db = read_db()
                for s in db.get("scripts", []):
                    rv = s.get("raw_video") or {}
                    if rv.get("path"):
                        rv["exists"] = Path(rv["path"]).exists()
                    for ev in s.get("edited_videos") or []:
                        if ev.get("path"):
                            ev["exists"] = Path(ev["path"]).exists()
                reconcile_and_enrich_db(db)
            self.send_json(db)
            return

        if path == "/api/activity":
            with DB_LOCK:
                db = reconcile_and_enrich_db(read_db())
            ev_type = (qs.get("type") or [""])[0].strip()
            status_raw = (qs.get("status") or [""])[0].strip()
            status_set = {x.strip() for x in status_raw.split(",") if x.strip()}
            script_f = (qs.get("script_id") or [""])[0].strip()
            direction = (qs.get("dir") or ["desc"])[0].strip().lower()
            try:
                raw_lim = int((qs.get("limit") or ["2000"])[0])
                limit = 0 if raw_lim <= 0 else min(5000, raw_lim)
            except Exception:
                limit = 2000

            feed = []
            for s in db.get("scripts", []):
                if script_f and s.get("id") != script_f:
                    continue
                has_raw = bool((s.get("raw_video") or {}).get("path"))
                has_edit = bool(s.get("edited_videos"))
                for ev in s.get("activity_log") or []:
                    if ev_type:
                        if ev_type == "raw":
                            if ev.get("type") not in ("raw_attached", "raw_detached"):
                                continue
                        elif ev.get("type") != ev_type:
                            continue
                    if status_set:
                        if ev_type in ("status_changed", "created"):
                            if ev.get("to_status") not in status_set:
                                continue
                        else:
                            if ev.get("to_status") not in status_set and s.get("status") not in status_set:
                                continue
                    feed.append({
                        **ev,
                        "script_id": s.get("id"),
                        "number": s.get("number"),
                        "title": s.get("title"),
                        "series": s.get("series"),
                        "current_status": s.get("status"),
                        "style": s.get("style"),
                        "has_raw": has_raw,
                        "has_edit": has_edit,
                    })
            feed.sort(key=lambda x: (_norm_ts(x.get("at")), _ev_seq(x), int(x.get("number") or 0)), reverse=(direction != "asc"))
            self.send_json({
                "updated_at": now_iso(),
                "total": len(feed),
                "events": feed if limit == 0 else feed[:limit],
            })
            return

        if path == "/api/recordings":
            self.send_json(list_recent_recordings())
            return

        if path == "/api/style-picks":
            sp = DATA_DIR / "style-picks.json"
            if sp.is_file():
                self.send_json(json.loads(sp.read_text(encoding="utf-8")))
            else:
                self.send_json({"picks": None})
            return

        if path == "/media":
            raw_p = (qs.get("path") or [""])[0]
            if not raw_p:
                self.send_json({"error": "missing path"}, 400)
                return
            p = Path(raw_p).expanduser()
            if not is_allowed_path(p) or not p.is_file():
                self.send_json({"error": "not found or forbidden"}, 404)
                return
            self.stream_file(p)
            return

        self.send_json({"error": "not found"}, 404)

    def stream_file(self, p: Path):
        size = p.stat().st_size
        ctype, _ = mimetypes.guess_type(str(p))
        if p.suffix.lower() == ".mov":
            ctype = "video/quicktime"
        elif p.suffix.lower() == ".mp4":
            ctype = "video/mp4"
        ctype = ctype or "application/octet-stream"

        range_hdr = self.headers.get("Range")
        start, end = 0, size - 1
        status = 200
        if range_hdr and range_hdr.startswith("bytes="):
            spec = range_hdr[6:].split(",")[0].strip()
            a, b = spec.split("-", 1)
            if a:
                start = int(a)
            if b:
                end = min(int(b), size - 1)
            else:
                end = min(start + 4 * 1024 * 1024 - 1, size - 1)
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = 206

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()

        try:
            with p.open("rb") as f:
                f.seek(start)
                rem = length
                while rem > 0:
                    chunk = f.read(min(262144, rem))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    rem -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/scripts":
            body = self.read_json_body()
            with DB_LOCK, ACTIVITY_LOCK:
                db = read_db()
                store = _read_activity_unlocked()
                nums = [int(s.get("number") or 0) for s in db["scripts"]]
                next_num = int(body.get("number") or (max(nums, default=0) + 1))
                slug = re.sub(r"[^a-z0-9]+", "-", (body.get("title") or f"script-{next_num}").lower()).strip("-")
                sid = body.get("id") or f"s{next_num}-{slug}"
                existing = {s["id"] for s in db["scripts"]}
                if sid in existing:
                    sid = f"{sid}-{int(time.time()) % 10000}"

                beats = body.get("beats") or {
                    "hook": body.get("hook", ""),
                    "value": body.get("value", ""),
                    "cta": body.get("cta", ""),
                    "close": body.get("close", ""),
                }
                spoken_all = " ".join(str(v) for v in beats.values() if v)
                wcount = len([w for w in re.findall(r"[A-Za-z0-9\$\x27\-]+", spoken_all) if re.search(r"[A-Za-z0-9]", w)])

                ts = now_iso()
                init_status = body.get("status") or "ready_to_record"
                if init_status not in STATUS_LABELS:
                    self.send_json({"error": f"Invalid status: {init_status}"}, 400)
                    return

                item = {
                    "id": sid,
                    "number": next_num,
                    "series": body.get("series") or "Launch Sprint",
                    "title": body.get("title") or f"Script {next_num}",
                    "topic": body.get("topic") or body.get("industry") or body.get("title") or "",
                    "framework": body.get("framework") or "One-Take Loop",
                    "style": body.get("style") or ("onyx" if next_num % 2 == 1 else "linen"),
                    "status": init_status,
                    "word_count": wcount,
                    "est_seconds": round(wcount / 150 * 60),
                    "ocr_hook": body.get("ocr_hook") or "",
                    "seo_phrase": body.get("seo_phrase") or "",
                    "beats": beats,
                    "publishing": body.get("publishing") or {
                        "yt_title": "",
                        "yt_description": "",
                        "social_caption": "",
                        "linkedin_priority": bool(body.get("linkedin_priority")),
                    },
                    "plan_notes": body.get("plan_notes") or "",
                    "raw_video": None,
                    "edited_videos": [],
                    "qa_sheet": None,
                    "platforms": {k: False for k in PLATFORM_LABELS},
                    "notes": body.get("notes") or "",
                    "created_at": ts,
                    "updated_at": ts,
                    "last_updated_at": ts,
                }
                db["scripts"].append(item)
                write_db(db)
                enriched = _commit_script_events_unlocked(store, item, [
                    _mk_event(
                        ts,
                        "created",
                        f"Added as {STATUS_LABELS.get(init_status, init_status)}",
                        actor=body.get("actor") or "you",
                        to_status=init_status,
                        detail=item["series"],
                        source="api",
                    )
                ], is_new=True)
            self.send_json(enriched, 201)
            return

        m_att = re.match(r"^/api/scripts/([^/]+)/attach-raw$", path)
        if m_att:
            sid = urllib.parse.unquote(m_att.group(1))
            body = self.read_json_body()
            src = Path(body.get("path", "")).expanduser()
            if not src.is_file() or not is_allowed_path(src):
                self.send_json({"error": f"File not found or not allowed: {src}"}, 400)
                return
            st = src.stat()
            size_mb = round(st.st_size / (1024 * 1024), 1)
            with DB_LOCK, ACTIVITY_LOCK:
                db = read_db()
                target = next((s for s in db["scripts"] if s["id"] == sid), None)
                if not target:
                    self.send_json({"error": "script not found"}, 404)
                    return
                store = _read_activity_unlocked()
                pre_dirty = _reconcile_single_unlocked(store, target)
                ts = now_iso()
                old_status = target.get("status")
                actor = body.get("actor") or "you"
                target["raw_video"] = {
                    "path": str(src.resolve()),
                    "filename": src.name,
                    "size_mb": size_mb,
                    "attached_at": ts,
                }
                new_evs = [
                    _mk_event(ts, "raw_attached", "Raw take attached", actor=actor, detail=f"{src.name} ({size_mb} MB)", source="api")
                ]
                if target["status"] in ("draft", "ready_to_record"):
                    target["status"] = "recorded"
                    new_evs.append(_mk_event(
                        ts, "status_changed", "Status → Recorded",
                        actor=actor, from_status=old_status, to_status="recorded",
                        detail="", source="api",
                    ))
                target["recorded_at"] = ts
                target["updated_at"] = ts
                target["last_updated_at"] = ts
                write_db(db)
                append_queue({
                    "event": "raw_attached",
                    "script_id": sid,
                    "number": target.get("number"),
                    "title": target.get("title"),
                    "style": target.get("style"),
                    "raw_path": str(src.resolve()),
                })
                enriched = _commit_script_events_unlocked(store, target, new_evs, pre_dirty=pre_dirty)
            self.send_json(enriched)
            return

        m_up = re.match(r"^/api/scripts/([^/]+)/upload-raw$", path)
        if m_up:
            sid = urllib.parse.unquote(m_up.group(1))
            with DB_LOCK:
                if not any(s["id"] == sid for s in read_db().get("scripts", [])):
                    self.send_json({"error": "script not found"}, 404)
                    return
            fname = safe_filename(urllib.parse.unquote(self.headers.get("X-Filename", f"{sid}.mov")))
            UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            dest = UPLOADS_DIR / f"{sid}__{int(time.time())}__{fname}"
            n = int(self.headers.get("Content-Length", "0"))
            written = 0
            with dest.open("wb") as out:
                rem = n
                while rem > 0:
                    chunk = self.rfile.read(min(524288, rem))
                    if not chunk:
                        break
                    out.write(chunk)
                    rem -= len(chunk)
                    written += len(chunk)
            size_mb = round(written / (1024 * 1024), 1)
            with DB_LOCK, ACTIVITY_LOCK:
                db = read_db()
                target = next((s for s in db["scripts"] if s["id"] == sid), None)
                if not target:
                    self.send_json({"error": "script not found"}, 404)
                    return
                store = _read_activity_unlocked()
                pre_dirty = _reconcile_single_unlocked(store, target)
                ts = now_iso()
                old_status = target.get("status")
                target["raw_video"] = {
                    "path": str(dest.resolve()),
                    "filename": fname,
                    "size_mb": size_mb,
                    "attached_at": ts,
                }
                new_evs = [
                    _mk_event(ts, "raw_attached", "Raw take uploaded", actor="you", detail=f"{fname} ({size_mb} MB)", source="api")
                ]
                if target["status"] in ("draft", "ready_to_record"):
                    target["status"] = "recorded"
                    new_evs.append(_mk_event(
                        ts, "status_changed", "Status → Recorded",
                        actor="you", from_status=old_status, to_status="recorded",
                        detail="", source="api",
                    ))
                target["recorded_at"] = ts
                target["updated_at"] = ts
                target["last_updated_at"] = ts
                write_db(db)
                append_queue({
                    "event": "raw_uploaded",
                    "script_id": sid,
                    "number": target.get("number"),
                    "title": target.get("title"),
                    "style": target.get("style"),
                    "raw_path": str(dest.resolve()),
                })
                enriched = _commit_script_events_unlocked(store, target, new_evs, pre_dirty=pre_dirty)
            self.send_json(enriched)
            return

        m_ed = re.match(r"^/api/scripts/([^/]+)/attach-edited$", path)
        if m_ed:
            sid = urllib.parse.unquote(m_ed.group(1))
            body = self.read_json_body()
            src = Path(body.get("path", "")).expanduser()
            if not src.is_file() or not is_allowed_path(src):
                self.send_json({"error": f"Edited file not found or not allowed: {src}"}, 400)
                return
            new_status = body.get("status") or "ready_to_post"
            if new_status not in STATUS_LABELS:
                self.send_json({"error": f"Invalid status: {new_status}"}, 400)
                return
            st = src.stat()
            size_mb = round(st.st_size / (1024 * 1024), 1)
            with DB_LOCK, ACTIVITY_LOCK:
                db = read_db()
                target = next((s for s in db["scripts"] if s["id"] == sid), None)
                if not target:
                    self.send_json({"error": "script not found"}, 404)
                    return
                store = _read_activity_unlocked()
                pre_dirty = _reconcile_single_unlocked(store, target)
                ts = now_iso()
                old_status = target.get("status")
                entry = {
                    "path": str(src.resolve()),
                    "filename": src.name,
                    "style": body.get("style") or target.get("style") or "onyx",
                    "duration_s": body.get("duration_s"),
                    "size_mb": size_mb,
                    "gate_status": body.get("gate_status") or "PASS",
                    "linked_at": ts,
                }
                evs = [e for e in (target.get("edited_videos") or []) if e.get("path") != entry["path"]]
                evs.insert(0, entry)
                target["edited_videos"] = evs
                if body.get("qa_sheet"):
                    target["qa_sheet"] = str(Path(body["qa_sheet"]).expanduser().resolve())
                target["status"] = new_status
                target["updated_at"] = ts
                target["last_updated_at"] = ts
                write_db(db)
                actor = body.get("actor") or "ai"
                new_evs = [
                    _mk_event(
                        ts, "edited_updated", "AI updated edited video",
                        actor=actor,
                        detail=f"{entry['filename']} · {entry['style']} · {entry['gate_status']}",
                        source="api",
                    )
                ]
                if new_status != old_status:
                    new_evs.append(_mk_event(
                        ts, "status_changed", f"Status → {STATUS_LABELS.get(new_status, new_status)}",
                        actor=actor, from_status=old_status, to_status=new_status,
                        detail="", source="api",
                    ))
                enriched = _commit_script_events_unlocked(store, target, new_evs, pre_dirty=pre_dirty)
            self.send_json(enriched)
            return

        if path == "/api/style-picks":
            body = self.read_json_body()
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            sp = DATA_DIR / "style-picks.json"
            payload = {
                "updated_at": now_iso(),
                "picks": body.get("picks", {}),
                "skin_previewed": body.get("skin_previewed", "onyx"),
                "note": body.get("note", ""),
            }
            _atomic_write_json(sp, payload)
            self.send_json({"ok": True, "saved": payload})
            return

        if path == "/api/reveal":
            body = self.read_json_body()
            p = Path(body.get("path", "")).expanduser()
            if not is_allowed_path(p) or not p.exists():
                self.send_json({"error": "path not found or not allowed"}, 404)
                return
            try:
                reveal_path(p)
                self.send_json({"ok": True})
            except Exception as e:
                self.send_json({"error": str(e)}, 500)
            return

        self.send_json({"error": "not found"}, 404)

    def do_PATCH(self):
        parsed = urllib.parse.urlparse(self.path)
        m = re.match(r"^/api/scripts/([^/]+)$", parsed.path)
        if not m:
            self.send_json({"error": "not found"}, 404)
            return
        sid = urllib.parse.unquote(m.group(1))
        body = self.read_json_body()
        if "status" in body and body["status"] not in STATUS_LABELS:
            self.send_json({"error": f"Invalid status: {body['status']}"}, 400)
            return
        with DB_LOCK, ACTIVITY_LOCK:
            db = read_db()
            target = next((s for s in db["scripts"] if s["id"] == sid), None)
            if not target:
                self.send_json({"error": "script not found"}, 404)
                return

            store = _read_activity_unlocked()
            pre_dirty = _reconcile_single_unlocked(store, target)

            ts = now_iso()
            actor = body.get("actor") or "you"
            old_status = target.get("status")
            old_style = target.get("style")
            old_notes = target.get("notes") or ""
            old_raw = target.get("raw_video")
            old_plats = dict(target.get("platforms") or {})
            old_beats = dict(target.get("beats") or {})
            old_pub = dict(target.get("publishing") or {})
            meta_keys = ("title", "series", "topic", "industry", "framework", "ocr_hook", "seo_phrase", "plan_notes")
            old_meta = {k: target.get(k) for k in meta_keys}
            new_evs: list[dict] = []

            for k in ("title", "series", "topic", "industry", "framework", "style", "status", "ocr_hook", "seo_phrase", "plan_notes", "notes"):
                if k in body:
                    target[k] = body[k]

            beats_changed = False
            if "beats" in body and isinstance(body["beats"], dict):
                target.setdefault("beats", {}).update(body["beats"])
                if dict(target["beats"]) != old_beats:
                    beats_changed = True
                    spoken_all = " ".join(str(v) for v in target["beats"].values() if v)
                    wcount = len([w for w in re.findall(r"[A-Za-z0-9\$\x27\-]+", spoken_all) if re.search(r"[A-Za-z0-9]", w)])
                    target["word_count"] = wcount
                    target["est_seconds"] = round(wcount / 150 * 60)
                    new_evs.append(_mk_event(ts, "script_edited", "Spoken script updated", actor=actor, detail=f"{wcount} words (~{target['est_seconds']}s)", source="api"))

            changed_meta = [k for k in meta_keys if k in body and target.get(k) != old_meta.get(k)]
            if changed_meta and not beats_changed:
                new_evs.append(_mk_event(ts, "script_edited", "Script metadata updated", actor=actor, detail=", ".join(changed_meta), source="api"))

            if "publishing" in body and isinstance(body["publishing"], dict):
                target.setdefault("publishing", {}).update(body["publishing"])
                if dict(target["publishing"]) != old_pub:
                    new_evs.append(_mk_event(ts, "script_edited", "Publishing copy updated", actor=actor, source="api"))

            if "platforms" in body and isinstance(body["platforms"], dict):
                target.setdefault("platforms", {}).update(body["platforms"])
                for pk, pv in body["platforms"].items():
                    if bool(pv) != bool(old_plats.get(pk)):
                        plbl = PLATFORM_LABELS.get(pk, pk)
                        new_evs.append(_mk_event(ts, "platform_updated", f"{plbl} → {'Live' if pv else 'Off'}", actor=actor, detail=pk, source="api"))
                if any(target["platforms"].values()) and target["status"] == "ready_to_post":
                    target["status"] = "posted"

            if "raw_video" in body and body["raw_video"] is None:
                target["raw_video"] = None
                if old_raw:
                    new_evs.append(_mk_event(ts, "raw_detached", "Raw take detached", actor=actor, detail=old_raw.get("filename") or "", source="api"))

            if "style" in body and target.get("style") != old_style:
                new_evs.append(_mk_event(ts, "script_edited", f"Style → {(target.get('style') or 'onyx').title()}", actor=actor, source="api"))
            if "notes" in body and (target.get("notes") or "") != old_notes:
                new_evs.append(_mk_event(ts, "script_edited", "Notes updated", actor=actor, detail=(target.get("notes") or "")[:140], source="api"))
            if target.get("status") != old_status:
                new_st = target.get("status")
                new_evs.append(_mk_event(
                    ts, "status_changed", f"Status → {STATUS_LABELS.get(new_st, new_st)}",
                    actor=actor, from_status=old_status, to_status=new_st,
                    detail="", source="api",
                ))

            if target.get("status") == "recorded" and not target.get("recorded_at"):
                target["recorded_at"] = ts
            if new_evs:
                target["updated_at"] = ts
                target["last_updated_at"] = ts
                write_db(db)
            enriched = _commit_script_events_unlocked(store, target, new_evs, pre_dirty=pre_dirty)
        self.send_json(enriched)


def configure_paths(*, data_dir: Path | None = None, recordings_dir: Path | None = None, renders_dir: Path | None = None):
    global DATA_DIR, DB_PATH, ACTIVITY_PATH, UPLOADS_DIR, QUEUE_PATH, RECORDINGS_DIR, RENDERS_DIR
    if data_dir is not None:
        DATA_DIR = data_dir.expanduser().resolve()
        DB_PATH = DATA_DIR / "library.json"
        ACTIVITY_PATH = DATA_DIR / "activity.json"
        UPLOADS_DIR = DATA_DIR / "uploads"
        QUEUE_PATH = DATA_DIR / "edit-queue.jsonl"
    if recordings_dir is not None:
        RECORDINGS_DIR = recordings_dir.expanduser().resolve()
    if renders_dir is not None:
        RENDERS_DIR = renders_dir.expanduser().resolve()


def main():
    global HOST, PORT
    parser = argparse.ArgumentParser(description="Shorts Studio — local short-form video pipeline & teleprompter.")
    parser.add_argument("--host", default=HOST, help="Host interface to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=PORT, help="Port to listen on (default: 4769)")
    parser.add_argument("--data-dir", type=Path, default=None, help="Directory for library.json, activity.json, and uploads")
    parser.add_argument("--recordings-dir", type=Path, default=None, help="Folder scanned for recent .mov/.mp4 raw recordings")
    parser.add_argument("--renders-dir", type=Path, default=None, help="Folder allowed for edited video renders")
    parser.add_argument("--no-seed", action="store_true", help="Do not seed demo scripts if library.json does not exist")
    args = parser.parse_args()

    HOST = args.host
    PORT = args.port
    configure_paths(data_dir=args.data_dir, recordings_dir=args.recordings_dir, renders_dir=args.renders_dir)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    if not args.no_seed and not DB_PATH.exists():
        import seed
        seed.seed_demo_library(DB_PATH)
        print(f"Seeded demo script library at {DB_PATH}", flush=True)

    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Shorts Studio listening on http://{HOST}:{PORT}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()

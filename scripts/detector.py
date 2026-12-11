# -*- coding: utf-8 -*-
"""
Zero-token local RP conversation detector, isolated user character library,
portrait asset scanner, and per-conversation preference manager for
antigravity-roleplay-helper.

Pure Python standard library (zero third-party dependencies).
"""

import json
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp", ".avif"}
DETECTOR_VERSION = 2

# Strong RP opening signals (Vol 1 opening directives & Vol 2+ XML startup packs)
RP_OPENING_PATTERNS = [
    re.compile(r"^\s*Write\s+.{1,40}?'s\s+next\s+reply\s+in\s+a\s+fictional\s+(?:chat|roleplay|story|conversation)\b", re.I),
    re.compile(r"^\s*\[(?:System\s+Command\s*:\s*)?Roleplay\s+Initialization\]", re.I),
    re.compile(r"^\s*(?:请|请你)?扮演.{0,40}?(?:和我对话|与我.*?(?:对话|角色扮演)|进行沉浸式角色扮演)", re.I),
    re.compile(r"(?:进行|开始)(?:一场|一段)?(?:深度|沉浸式)?角色扮演", re.I),
    re.compile(r"请完全代入以下角色设定", re.I),
    re.compile(r"===\s*角色设定开始\s*===", re.I),
    re.compile(r"开场提示词为\s*[:：]", re.I),
    re.compile(r"沉浸式角色扮演对话", re.I),
    re.compile(r"无缝承接.*?<recent_dialogue>", re.I | re.S),
]

# Negative utility / meta-task guards (remake pack generation, novel export, dev handoff)
UTILITY_OPENING_PATTERNS = [
    re.compile(r"^\s*(?:帮我)?给.{0,120}?生成.{0,20}?(?:启动包|下一卷|续写)", re.I),
    re.compile(r"^\s*(?:帮我)?(?:打包下一卷|生成重开启动包|导出.*?(?:小说|epub|txt))", re.I),
    re.compile(r"^\s*开发上下文交接摘要", re.I),
]

XML_RP_TAGS = ("<worldbook>", "<character_card>", "<story_memory>", "<recent_dialogue>", "<current_story_status>")

DEFAULT_PREFS = {
    "mode": "auto",          # "auto" | "manual"
    "enabled": True,         # master show/hide switch inside panel
    "fit": "contain",        # "contain" (全身) | "cover" (半身特写)
    "manual_character_id": None,
    "selected_portrait": {}, # character_id -> filename
}


def get_paths(plugin_root: Optional[str] = None, data_dir: Optional[str] = None) -> Tuple[Path, Path]:
    """
    Resolve plugin_root (code/templates/UI) and data_dir (isolated user data:
    characters.json, portraits/, session_cache.json, conversations/*.json).
    """
    root = Path(plugin_root or os.environ.get("PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
    default_data = Path.home() / ".gemini" / "antigravity" / "plugin_data" / root.name
    data = Path(data_dir or os.environ.get("PLUGIN_DATA") or default_data)
    data.mkdir(parents=True, exist_ok=True)
    (data / "portraits").mkdir(parents=True, exist_ok=True)
    return root, data


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _characters_config_path(data_dir: Path) -> Path:
    return data_dir / "characters.json"


def _portraits_root(data_dir: Path) -> Path:
    p = data_dir / "portraits"
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_character_library(plugin_root: Path, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Load user characters from data_dir/characters.json AND auto-discover any
    subfolders created inside data_dir/portraits/ (plus optional fallback scan of
    plugin_root/portraits/).
    """
    if data_dir is None:
        _, data_dir = get_paths(str(plugin_root))

    cfg_path = _characters_config_path(data_dir)
    cfg = _read_json(cfg_path, {"version": 1, "characters": []})
    chars: List[Dict[str, Any]] = []
    seen_folders = set()
    portraits_root = _portraits_root(data_dir)

    for item in cfg.get("characters", []):
        name = (item.get("name") or "").strip()
        if not name:
            continue
        folder_name = (item.get("folder") or name).strip()
        folder_path = portraits_root / folder_name
        folder_path.mkdir(parents=True, exist_ok=True)
        seen_folders.add(folder_name.lower())

        aliases = list(dict.fromkeys([a.strip() for a in (item.get("aliases") or []) if a and a.strip()] + [name]))
        if item.get("full_name") and item["full_name"] not in aliases:
            aliases.insert(0, item["full_name"])

        chars.append({
            "id": item.get("id") or folder_name,
            "name": name,
            "full_name": item.get("full_name") or name,
            "aliases": aliases,
            "accent": item.get("accent") or "#a78bfa",
            "subtitle": item.get("subtitle") or "",
            "folder": folder_name,
            "folder_path": str(folder_path),
            "extra_dirs": [str(p) for p in (item.get("extra_dirs") or []) if p],
        })

    # Auto-discover any extra folders inside data_dir/portraits/
    for sub in sorted(portraits_root.iterdir()):
        if sub.is_dir() and not sub.name.startswith(".") and sub.name.lower() not in seen_folders:
            seen_folders.add(sub.name.lower())
            chars.append({
                "id": sub.name,
                "name": sub.name,
                "full_name": sub.name,
                "aliases": [sub.name],
                "accent": "#a78bfa",
                "subtitle": "",
                "folder": sub.name,
                "folder_path": str(sub),
                "extra_dirs": [],
            })

    # Attach portrait file lists (primary: data_dir/portraits/<folder>, extra_dirs, optional plugin_root/portraits/<folder>)
    legacy_root = plugin_root / "portraits"
    for ch in chars:
        files = []
        search_dirs = [Path(ch["folder_path"])] + [Path(d) for d in ch["extra_dirs"]]
        legacy_sub = legacy_root / ch["folder"]
        if legacy_sub.is_dir() and legacy_sub.resolve() != Path(ch["folder_path"]).resolve():
            search_dirs.append(legacy_sub)
        seen_files = set()
        for d in search_dirs:
            if not d.is_dir():
                continue
            for fp in sorted(d.iterdir(), key=lambda p: p.name.lower()):
                if fp.is_file() and fp.suffix.lower() in IMAGE_EXTS:
                    key = fp.name.lower()
                    if key in seen_files:
                        continue
                    seen_files.add(key)
                    files.append({
                        "filename": fp.name,
                        "label": fp.stem,
                        "path": str(fp),
                        "size": fp.stat().st_size,
                    })
        ch["portraits"] = files

    return chars


def _decode_varint(buf: bytes, offset: int) -> Tuple[int, int]:
    result = 0
    shift = 0
    while offset < len(buf):
        b = buf[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        shift += 7
        if not (b & 0x80):
            break
    return result, offset


def _parse_protobuf(buf: bytes) -> Dict[int, List[Any]]:
    fields: Dict[int, List[Any]] = {}
    offset = 0
    limit = len(buf)
    while offset < limit:
        tag_wire, offset = _decode_varint(buf, offset)
        if offset > limit:
            break
        wire_type = tag_wire & 0x07
        field_num = tag_wire >> 3
        if wire_type == 0:
            val, offset = _decode_varint(buf, offset)
            fields.setdefault(field_num, []).append(val)
        elif wire_type == 1:
            offset += 8
        elif wire_type == 2:
            length, offset = _decode_varint(buf, offset)
            val = buf[offset : offset + length]
            offset += length
            fields.setdefault(field_num, []).append(val)
        elif wire_type == 5:
            offset += 4
        else:
            break
    return fields


def _extract_turn1_from_db(conversation_id: str) -> str:
    """Fallback for older Antigravity conversations stored only in conversations/<uuid>.db."""
    if not conversation_id:
        return ""
    db_path = Path.home() / ".gemini" / "antigravity" / "conversations" / f"{conversation_id.lower()}.db"
    if not db_path.is_file():
        return ""
    conn = None
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1.0)
        cur = conn.cursor()
        cur.execute(
            "SELECT step_payload FROM steps WHERE step_type = 14 ORDER BY CAST(idx AS INTEGER) ASC LIMIT 3"
        )
        for (payload,) in cur.fetchall():
            if not payload:
                continue
            fields = _parse_protobuf(payload)
            for f19 in fields.get(19, []):
                if not isinstance(f19, bytes):
                    continue
                sub = _parse_protobuf(f19)
                text = ""
                if 2 in sub and isinstance(sub[2][0], bytes):
                    text = sub[2][0].decode("utf-8", errors="ignore").strip()
                elif 3 in sub and isinstance(sub[3][0], bytes):
                    sub3 = _parse_protobuf(sub[3][0])
                    if 1 in sub3 and isinstance(sub3[1][0], bytes):
                        text = sub3[1][0].decode("utf-8", errors="ignore").strip()
                if text:
                    m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", text, flags=re.DOTALL)
                    return (m.group(1) if m else text).strip()
    except Exception:
        return ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return ""


def extract_turn1_user_text(
    transcript_path: Optional[str] = None,
    conversation_id: Optional[str] = None,
    fallback_last_input: Optional[str] = None,
) -> str:
    """
    Fast extraction of Turn-1 user prompt. Stops immediately after reading the
    first USER_INPUT line (~1ms), with SQLite .db fallback for older chats.
    """
    candidates: List[Path] = []
    if transcript_path:
        tp = Path(transcript_path)
        candidates.append(tp.parent / "transcript_full.jsonl")
        candidates.append(tp)
    if conversation_id:
        brain_logs = Path.home() / ".gemini" / "antigravity" / "brain" / conversation_id / ".system_generated" / "logs"
        candidates.append(brain_logs / "transcript_full.jsonl")
        candidates.append(brain_logs / "transcript.jsonl")

    seen = set()
    for path in candidates:
        norm = str(path).lower()
        if norm in seen or not path.is_file():
            continue
        seen.add(norm)
        try:
            with path.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    if obj.get("type") == "USER_INPUT" and obj.get("source") == "USER_EXPLICIT":
                        raw = obj.get("content") or ""
                        m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", raw, flags=re.DOTALL)
                        return (m.group(1) if m else raw).strip()
        except Exception:
            continue

    if conversation_id:
        db_text = _extract_turn1_from_db(conversation_id)
        if db_text:
            return db_text

    return (fallback_last_input or "").strip()


def detect_rp_and_character(turn1_text: str, characters: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Determine whether Turn 1 starts a roleplay conversation and match it against
    the character library. Pure heuristic, 0 LLM tokens.
    """
    text = (turn1_text or "").strip()
    if not text:
        return {
            "is_rp": False,
            "character_id": None,
            "character_name": None,
            "reason": "empty_turn1",
        }

    head = text[:320]
    head_short = text[:200]

    has_rp_opening = any(pat.search(head) for pat in RP_OPENING_PATTERNS)
    xml_hits = sum(1 for tag in XML_RP_TAGS if tag in text.lower())
    has_xml_pack = xml_hits >= 2
    is_utility = any(pat.search(head) for pat in UTILITY_OPENING_PATTERNS)

    if is_utility and not (has_rp_opening or has_xml_pack):
        return {
            "is_rp": False,
            "character_id": None,
            "character_name": None,
            "reason": "utility_task",
        }

    if not (has_rp_opening or has_xml_pack):
        return {
            "is_rp": False,
            "character_id": None,
            "character_name": None,
            "reason": "no_rp_signal",
        }

    matched = None
    match_source = ""

    best_pos = None
    for ch in characters:
        for alias in ch["aliases"]:
            idx = head_short.lower().find(alias.lower())
            if idx != -1:
                if best_pos is None or idx < best_pos[0]:
                    best_pos = (idx, ch)
    if best_pos is not None:
        matched = best_pos[1]
        match_source = "opening_directive"

    if matched is None:
        sample = text[:8000].lower()
        best_count = 0
        for ch in characters:
            cnt = sum(sample.count(alias.lower()) for alias in ch["aliases"])
            if cnt > best_count:
                best_count = cnt
                matched = ch
        if matched is not None:
            match_source = "turn1_body"

    if matched is None:
        return {
            "is_rp": True,
            "character_id": None,
            "character_name": None,
            "reason": "rp_detected_unknown_char",
        }

    return {
        "is_rp": True,
        "character_id": matched["id"],
        "character_name": matched["name"],
        "reason": f"{'xml_pack' if has_xml_pack else 'rp_opening'}+{match_source}",
    }


def resolve_conversation_session(
    conversation_id: str,
    transcript_path: Optional[str],
    last_user_input: Optional[str],
    plugin_root: Path,
    data_dir: Path,
    write_active: bool = True,
) -> Dict[str, Any]:
    cache_path = data_dir / "session_cache.json"
    active_path = data_dir / "active_session.json"
    cache = _read_json(cache_path, {})
    characters = load_character_library(plugin_root, data_dir)
    char_ids = {c["id"] for c in characters}

    cached = cache.get(conversation_id)
    need_detect = (
        not isinstance(cached, dict)
        or cached.get("detector_version") != DETECTOR_VERSION
        or (cached.get("is_rp") and cached.get("character_id") not in char_ids)
    )

    if need_detect:
        turn1 = extract_turn1_user_text(
            transcript_path=transcript_path,
            conversation_id=conversation_id,
            fallback_last_input=last_user_input,
        )
        result = detect_rp_and_character(turn1, characters)
        if result.get("reason") != "empty_turn1":
            cache[conversation_id] = {
                **result,
                "detector_version": DETECTOR_VERSION,
                "cached_at": int(time.time()),
            }
            if len(cache) > 300:
                oldest = sorted(cache.items(), key=lambda kv: kv[1].get("cached_at", 0))[:-250]
                for k, _ in oldest:
                    cache.pop(k, None)
            _write_json_atomic(cache_path, cache)
    else:
        result = cached

    session = {
        "conversation_id": conversation_id,
        "is_rp": bool(result.get("is_rp")),
        "character_id": result.get("character_id"),
        "character_name": result.get("character_name"),
        "reason": result.get("reason", ""),
        "updated_at": int(time.time()),
    }
    if write_active:
        _write_json_atomic(active_path, session)
    return session


def update_session_state(
    conversation_id: str,
    transcript_path: Optional[str],
    last_user_input: Optional[str],
    plugin_root: Path,
    data_dir: Path,
) -> Dict[str, Any]:
    return resolve_conversation_session(
        conversation_id=conversation_id,
        transcript_path=transcript_path,
        last_user_input=last_user_input,
        plugin_root=plugin_root,
        data_dir=data_dir,
        write_active=True,
    )


def load_active_session(data_dir: Path) -> Dict[str, Any]:
    return _read_json(
        data_dir / "active_session.json",
        {
            "conversation_id": "",
            "is_rp": False,
            "character_id": None,
            "character_name": None,
            "reason": "no_active_session",
            "updated_at": 0,
        },
    )


def _conv_prefs_path(data_dir: Path, conversation_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", conversation_id.strip().lower())
    return data_dir / "conversations" / f"{safe_id}.json"


def load_prefs(data_dir: Path, conversation_id: Optional[str] = None) -> Dict[str, Any]:
    global_prefs = _read_json(data_dir / "prefs.json", dict(DEFAULT_PREFS))
    if not conversation_id:
        merged = dict(DEFAULT_PREFS)
        merged.update(global_prefs)
        merged["selected_portrait"] = dict(global_prefs.get("selected_portrait") or {})
        return merged

    cpath = _conv_prefs_path(data_dir, conversation_id)
    conv_prefs = _read_json(cpath, {})
    merged = dict(DEFAULT_PREFS)
    for k in ("mode", "enabled", "fit", "manual_character_id"):
        if k in conv_prefs:
            merged[k] = conv_prefs[k]
    sp = dict(global_prefs.get("selected_portrait") or {})
    if isinstance(conv_prefs.get("selected_portrait"), dict):
        sp.update(conv_prefs["selected_portrait"])
    merged["selected_portrait"] = sp
    merged["conversation_id"] = conversation_id
    return merged


def save_prefs(
    data_dir: Path,
    updates: Dict[str, Any],
    conversation_id: Optional[str] = None,
) -> Dict[str, Any]:
    if conversation_id:
        cpath = _conv_prefs_path(data_dir, conversation_id)
        conv_prefs = _read_json(cpath, {"conversation_id": conversation_id})
        for k in ("mode", "enabled", "fit", "manual_character_id"):
            if k in updates:
                conv_prefs[k] = updates[k]
        if isinstance(updates.get("selected_portrait"), dict):
            sp = dict(conv_prefs.get("selected_portrait") or {})
            sp.update(updates["selected_portrait"])
            conv_prefs["selected_portrait"] = sp
        conv_prefs["updated_at"] = int(time.time())
        _write_json_atomic(cpath, conv_prefs)
        return load_prefs(data_dir, conversation_id)

    prefs = load_prefs(data_dir, None)
    for k in ("mode", "enabled", "fit", "manual_character_id"):
        if k in updates:
            prefs[k] = updates[k]
    if isinstance(updates.get("selected_portrait"), dict):
        sp = dict(prefs.get("selected_portrait") or {})
        sp.update(updates["selected_portrait"])
        prefs["selected_portrait"] = sp
    _write_json_atomic(data_dir / "prefs.json", prefs)
    return prefs


def _slugify_char_id(name: str, existing_ids: set) -> str:
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()
    base = ascii_part if ascii_part else re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("_")
    if not base:
        base = f"char_{int(time.time())}"
    cid = base
    n = 2
    while cid in existing_ids:
        cid = f"{base}_{n}"
        n += 1
    return cid


def upsert_character(
    data_dir: Path,
    name: str,
    full_name: str = "",
    aliases: Optional[List[str]] = None,
    subtitle: str = "",
    accent: str = "",
    folder: str = "",
    extra_dirs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Create or update a character entry in data_dir/characters.json and ensure
    its data_dir/portraits/<folder>/ directory exists.
    """
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("角色名不能为空")

    cfg_path = _characters_config_path(data_dir)
    cfg = _read_json(cfg_path, {"version": 1, "characters": []})
    items: List[Dict[str, Any]] = list(cfg.get("characters") or [])

    target = None
    for item in items:
        if (
            (item.get("name") or "").strip().lower() == clean_name.lower()
            or (item.get("id") or "").strip().lower() == clean_name.lower()
            or (item.get("full_name") or "").strip().lower() == clean_name.lower()
        ):
            target = item
            break

    clean_full = (full_name or "").strip()
    clean_aliases = [a.strip() for a in (aliases or []) if a and a.strip()]
    clean_extra = [str(Path(d.strip())) for d in (extra_dirs or []) if d and d.strip()]
    safe_folder = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", (folder or clean_name)).strip() or clean_name

    if target is None:
        existing_ids = {str(x.get("id") or "").lower() for x in items}
        merged_aliases = list(dict.fromkeys(([clean_full] if clean_full else []) + [clean_name] + clean_aliases))
        target = {
            "id": _slugify_char_id(clean_name, existing_ids),
            "name": clean_name,
            "full_name": clean_full or clean_name,
            "aliases": merged_aliases,
            "accent": (accent or "").strip() or "#a78bfa",
            "subtitle": (subtitle or "").strip(),
            "folder": safe_folder,
            "extra_dirs": clean_extra,
        }
        items.append(target)
    else:
        if clean_full:
            target["full_name"] = clean_full
        if subtitle:
            target["subtitle"] = subtitle.strip()
        if accent:
            target["accent"] = accent.strip()
        if folder:
            target["folder"] = safe_folder
        if clean_aliases or clean_full:
            merged = list(dict.fromkeys(
                (target.get("aliases") or [])
                + ([clean_full] if clean_full else [])
                + [clean_name]
                + clean_aliases
            ))
            target["aliases"] = merged
        if clean_extra:
            merged_dirs = list(dict.fromkeys((target.get("extra_dirs") or []) + clean_extra))
            target["extra_dirs"] = merged_dirs

    portraits_dir = _portraits_root(data_dir) / target["folder"]
    portraits_dir.mkdir(parents=True, exist_ok=True)

    cfg["version"] = cfg.get("version") or 1
    cfg["characters"] = items
    _write_json_atomic(cfg_path, cfg)
    return {**target, "folder_path": str(portraits_dir)}


def remove_character(data_dir: Path, name_or_id: str) -> bool:
    """Remove a character entry from data_dir/characters.json (never deletes image files)."""
    key = (name_or_id or "").strip().lower()
    if not key:
        return False
    cfg_path = _characters_config_path(data_dir)
    cfg = _read_json(cfg_path, {"version": 1, "characters": []})
    items = list(cfg.get("characters") or [])
    new_items = [
        item for item in items
        if key not in {
            str(item.get("id") or "").strip().lower(),
            str(item.get("name") or "").strip().lower(),
            str(item.get("full_name") or "").strip().lower(),
        }
    ]
    if len(new_items) == len(items):
        return False
    cfg["characters"] = new_items
    _write_json_atomic(cfg_path, cfg)
    return True

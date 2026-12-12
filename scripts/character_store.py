# -*- coding: utf-8 -*-
"""
Chara Card V2/V3 character store for antigravity-roleplay-helper.

Stores each character as an independent JSON file under:
    <PLUGIN_DATA>/characters/<id>.json

Compatible with SillyTavern Chara Card V2 & V3 JSON exports:
  - Accepts V3, V2, and V1 flat JSON on import/read.
  - Filters placeholder strings (e.g. ",,", "none"), normalizes CRLF, and strips
    leading/trailing zero-width characters.
  - Consolidates character_book into a single constant entry on save while still
    reading multi-entry books safely if present on disk.
  - Stores Antigravity-specific metadata under data.extensions.antigravity_rp.
  - Smoothly migrates legacy <PLUGIN_DATA>/characters.json once without deleting it.

Pure Python standard library (zero third-party dependencies).
"""

import datetime
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp", ".avif"}
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
PLACEHOLDER_PUNCT_RE = re.compile(r"^[,，.。;；:：\s\-_~`'\"]+$")
CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]")


# ---------------------------------------------------------------------------
# Basic text & JSON utilities
# ---------------------------------------------------------------------------

def clean_text(text: Any) -> str:
    """Normalize line endings and strip leading/trailing zero-width chars and outer whitespace."""
    if text is None:
        return ""
    s = str(text).replace("\r\n", "\n").replace("\r", "\n")
    s = ZERO_WIDTH_RE.sub("", s)
    return s.strip()


def is_placeholder_text(text: Any) -> bool:
    """Detect empty or SillyTavern placeholder strings such as ',,' or 'none'."""
    s = clean_text(text)
    if not s:
        return True
    if s.lower() == "none":
        return True
    if len(s) <= 8 and PLACEHOLDER_PUNCT_RE.match(s):
        return True
    return False


def meaningful_text(text: Any) -> str:
    """Return cleaned text or empty string if it is only a placeholder."""
    return "" if is_placeholder_text(text) else clean_text(text)


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def characters_dir(data_dir: Path) -> Path:
    p = data_dir / "characters"
    p.mkdir(parents=True, exist_ok=True)
    return p


def portraits_root(data_dir: Path) -> Path:
    p = data_dir / "portraits"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sanitize_folder_name(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", (name or "").strip()).strip(". ")
    return cleaned or f"char_{int(time.time())}"


def slugify_char_id(name: str, existing_ids: Optional[set] = None) -> str:
    existing = {x.lower() for x in (existing_ids or set())}
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "_", (name or "")).strip("_").lower()
    if ascii_part:
        base = ascii_part
    else:
        base = re.sub(r'[\\/:*?"<>|\s]+', "_", (name or "")).strip("_")
    if not base:
        base = f"char_{int(time.time())}"
    cid = base
    n = 2
    while cid.lower() in existing:
        cid = f"{base}_{n}"
        n += 1
    return cid


def character_file_path(data_dir: Path, char_id: str) -> Path:
    safe = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", (char_id or "").strip())
    if not safe:
        raise ValueError("character_id 不能为空")
    return characters_dir(data_dir) / f"{safe}.json"


# ---------------------------------------------------------------------------
# Character book & greetings carousel helpers
# ---------------------------------------------------------------------------

def extract_worldbook_text(card_or_book: Any) -> str:
    """
    Extract flattened worldbook text from either a full card dict or a character_book dict.
    Supports both single-entry books and multi-entry SillyTavern books (list or dict of entries).
    """
    if not isinstance(card_or_book, dict):
        return ""
    if "data" in card_or_book and isinstance(card_or_book["data"], dict):
        book = card_or_book["data"].get("character_book")
    elif "character_book" in card_or_book:
        book = card_or_book.get("character_book")
    else:
        book = card_or_book

    if not isinstance(book, dict):
        return ""

    raw_entries = book.get("entries")
    if isinstance(raw_entries, dict):
        entries = list(raw_entries.values())
    elif isinstance(raw_entries, list):
        entries = raw_entries
    else:
        return ""

    indexed: List[Tuple[Tuple[int, int, int, int], Dict[str, Any]]] = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        if entry.get("enabled") is False:
            continue
        content = meaningful_text(entry.get("content"))
        if not content:
            continue
        ext = entry.get("extensions") if isinstance(entry.get("extensions"), dict) else {}
        ins_order = entry.get("insertion_order")
        disp_idx = ext.get("display_index")
        entry_id = entry.get("id")
        sort_key = (
            int(ins_order) if isinstance(ins_order, (int, float)) else 100,
            int(disp_idx) if isinstance(disp_idx, (int, float)) else 999999,
            int(entry_id) if isinstance(entry_id, (int, float)) else 999999,
            idx,
        )
        indexed.append((sort_key, entry))

    if not indexed:
        return ""

    indexed.sort(key=lambda pair: pair[0])
    multi = len(indexed) > 1
    parts: List[str] = []
    for _, entry in indexed:
        content = meaningful_text(entry.get("content"))
        comment = meaningful_text(entry.get("comment") or entry.get("name"))
        if multi and comment and not content.startswith(f"## {comment}") and not content.startswith(f"# {comment}"):
            parts.append(f"## {comment}\n{content}")
        else:
            parts.append(content)
    return "\n\n".join(parts)


def make_single_entry_book(content: str, name: str = "角色世界书") -> Dict[str, Any]:
    """Build a standard V2 character_book with a single constant entry."""
    return {
        "name": meaningful_text(name) or "角色世界书",
        "entries": [
            {
                "id": 0,
                "keys": [],
                "content": meaningful_text(content),
                "enabled": True,
                "constant": True,
                "insertion_order": 100,
                "position": "before_char",
                "extensions": {},
            }
        ],
    }


def get_greetings(card: Dict[str, Any]) -> List[str]:
    """Return unified greetings list: [first_mes, *alternate_greetings] (excluding placeholders)."""
    data = card.get("data") if isinstance(card.get("data"), dict) else card
    out: List[str] = []
    first = meaningful_text(data.get("first_mes"))
    if first:
        out.append(first)
    alts = data.get("alternate_greetings")
    if isinstance(alts, list):
        for item in alts:
            cleaned = meaningful_text(item)
            if cleaned:
                out.append(cleaned)
    return out


def set_greetings(card: Dict[str, Any], greetings: List[str], default_index: int = 0) -> Dict[str, Any]:
    """
    Write a unified greetings list back into data.first_mes and data.alternate_greetings.
    If default_index is valid, moves that item to first_mes and preserves the rest in order.
    """
    cleaned = [meaningful_text(g) for g in (greetings or []) if meaningful_text(g)]
    data = card.setdefault("data", {})
    if not cleaned:
        data["first_mes"] = ""
        data["alternate_greetings"] = []
    else:
        idx = default_index if 0 <= default_index < len(cleaned) else 0
        primary = cleaned[idx]
        rest = [g for i, g in enumerate(cleaned) if i != idx]
        data["first_mes"] = primary
        data["alternate_greetings"] = rest
    # Keep top-level V1 compatibility mirror aligned
    card["first_mes"] = data["first_mes"]
    return card


def get_character_description_combined(card: Dict[str, Any]) -> str:
    """
    Read character core setting for XML assembly:
    data.description, plus non-empty personality / scenario appended cleanly.
    """
    data = card.get("data") if isinstance(card.get("data"), dict) else card
    parts: List[str] = []
    desc = meaningful_text(data.get("description"))
    if desc:
        parts.append(desc)
    personality = meaningful_text(data.get("personality"))
    if personality:
        parts.append(f"## 性格补充\n{personality}")
    scenario = meaningful_text(data.get("scenario"))
    if scenario:
        parts.append(f"## 初始场景设定\n{scenario}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Sprite path resolution & scanning
# ---------------------------------------------------------------------------

def to_portable_sprite_ref(data_dir: Path, path_or_ref: str) -> str:
    """Convert a path under data_dir to a POSIX-style relative string; keep external paths absolute."""
    raw = (path_or_ref or "").strip()
    if not raw:
        return ""
    p = Path(raw)
    try:
        resolved_data = data_dir.resolve()
        if p.is_absolute():
            rel = p.resolve().relative_to(resolved_data)
            return rel.as_posix()
        # Already relative
        return Path(raw).as_posix()
    except Exception:
        return str(p)


def resolve_sprite_path(
    data_dir: Path,
    sprite_ref: Optional[str],
    search_dirs: Optional[List[Path]] = None,
) -> Optional[Path]:
    """
    Resolve a sprite reference (relative to data_dir, absolute path, or bare filename)
    to an existing local file Path.
    """
    raw = (sprite_ref or "").strip()
    if not raw or raw.lower() == "none":
        return None

    cand = Path(raw)
    if cand.is_absolute() and cand.is_file():
        return cand

    rel_cand = data_dir / raw
    if rel_cand.is_file():
        return rel_cand

    # Bare filename lookup inside character sprite directories
    name_only = cand.name
    for d in (search_dirs or []):
        if not d or not d.is_dir():
            continue
        fp = d / name_only
        if fp.is_file():
            return fp
        # Case-insensitive fallback on filename
        lower_name = name_only.lower()
        for child in d.iterdir():
            if child.is_file() and child.name.lower() == lower_name:
                return child
    return None


def scan_character_portraits(
    data_dir: Path,
    folder_name: str,
    sprite_dir: str = "",
    extra_dirs: Optional[List[str]] = None,
    plugin_root: Optional[Path] = None,
) -> Tuple[Path, List[Dict[str, Any]]]:
    """
    Scan primary sprite directory, extra_dirs, and optional legacy plugin_root/portraits/<folder>.
    Returns (primary_dir_path, portrait_list).
    """
    p_root = portraits_root(data_dir)
    if sprite_dir:
        sd = Path(sprite_dir)
        primary_dir = sd if sd.is_absolute() else (data_dir / sd)
    else:
        primary_dir = p_root / sanitize_folder_name(folder_name)
    primary_dir.mkdir(parents=True, exist_ok=True)

    search_dirs: List[Path] = [primary_dir]
    # Also include default portraits/<folder> if sprite_dir pointed elsewhere
    default_dir = p_root / sanitize_folder_name(folder_name)
    if default_dir.is_dir():
        try:
            if default_dir.resolve() != primary_dir.resolve():
                search_dirs.append(default_dir)
        except Exception:
            search_dirs.append(default_dir)

    for d in (extra_dirs or []):
        if d and str(d).strip():
            ep = Path(str(d).strip())
            if not ep.is_absolute():
                ep = data_dir / ep
            search_dirs.append(ep)

    if plugin_root is not None:
        legacy_sub = plugin_root / "portraits" / sanitize_folder_name(folder_name)
        if legacy_sub.is_dir():
            try:
                if legacy_sub.resolve() != primary_dir.resolve():
                    search_dirs.append(legacy_sub)
            except Exception:
                search_dirs.append(legacy_sub)

    files: List[Dict[str, Any]] = []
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
                    "ref": to_portable_sprite_ref(data_dir, str(fp)),
                    "size": fp.stat().st_size,
                })
    return primary_dir, files


# ---------------------------------------------------------------------------
# Token estimation
# ---------------------------------------------------------------------------

def estimate_text_tokens(text: str) -> int:
    """Lightweight mixed CJK/ASCII token estimate without external tokenizers."""
    s = clean_text(text)
    if not s:
        return 0
    cjk_count = len(CJK_RE.findall(s))
    other_count = len(s) - cjk_count
    return int(round(cjk_count * 0.85 + other_count * 0.28))


def estimate_card_static_tokens(card: Dict[str, Any]) -> Dict[str, int]:
    """Estimate static-layer token footprint for a character card."""
    data = card.get("data") if isinstance(card.get("data"), dict) else card
    desc_text = get_character_description_combined(card)
    wb_text = extract_worldbook_text(card)
    example_text = meaningful_text(data.get("mes_example"))
    sys_text = meaningful_text(data.get("system_prompt"))

    desc_tok = estimate_text_tokens(desc_text)
    wb_tok = estimate_text_tokens(wb_text)
    ex_tok = estimate_text_tokens(example_text)
    sys_tok = estimate_text_tokens(sys_text)
    # Include modest XML wrapper overhead (~120 tokens)
    total = desc_tok + wb_tok + ex_tok + sys_tok + (120 if (desc_tok or wb_tok) else 0)
    return {
        "description": desc_tok,
        "worldbook": wb_tok,
        "mes_example": ex_tok,
        "system_prompt": sys_tok,
        "total": total,
    }


# ---------------------------------------------------------------------------
# Chara Card V2/V3 normalization
# ---------------------------------------------------------------------------

def normalize_card(
    raw: Dict[str, Any],
    data_dir: Path,
    char_id: Optional[str] = None,
    existing_ids: Optional[set] = None,
    consolidate_worldbook: bool = True,
) -> Dict[str, Any]:
    """
    Normalize a V1, V2, or V3 SillyTavern character card dict into our canonical
    Chara Card V2/V3 storage schema, preserving unknown extensions and keeping
    top-level V1 compatibility fields in sync.
    """
    src = dict(raw or {})
    if isinstance(src.get("data"), dict):
        d_in = dict(src["data"])
    else:
        d_in = dict(src)

    ext_in = dict(d_in.get("extensions")) if isinstance(d_in.get("extensions"), dict) else {}
    rp_ext = dict(ext_in.get("antigravity_rp")) if isinstance(ext_in.get("antigravity_rp"), dict) else {}

    name_raw = clean_text(d_in.get("name") or src.get("name") or rp_ext.get("full_name") or rp_ext.get("short_name"))
    short_name = clean_text(rp_ext.get("short_name") or name_raw)
    full_name = clean_text(rp_ext.get("full_name") or name_raw or short_name)
    if not name_raw:
        name_raw = full_name or short_name or "未命名角色"
    if not short_name:
        short_name = name_raw
    if not full_name:
        full_name = name_raw

    cid = clean_text(char_id or rp_ext.get("id"))
    if not cid:
        cid = slugify_char_id(short_name or name_raw, existing_ids=existing_ids)

    folder_name = sanitize_folder_name(rp_ext.get("folder") or short_name or cid)
    sprite_dir_raw = clean_text(rp_ext.get("sprite_dir"))
    sprite_dir = sprite_dir_raw if sprite_dir_raw else f"portraits/{folder_name}"

    raw_aliases = rp_ext.get("aliases") or []
    if isinstance(raw_aliases, str):
        raw_aliases = [x.strip() for x in raw_aliases.replace("，", ",").split(",") if x.strip()]
    aliases = list(dict.fromkeys(
        [a for a in ([full_name, short_name, name_raw] + [clean_text(x) for x in raw_aliases]) if a]
    ))

    extra_dirs = [clean_text(p) for p in (rp_ext.get("extra_dirs") or []) if clean_text(p)]
    avatar_ref = clean_text(rp_ext.get("avatar"))
    default_sprite_ref = clean_text(rp_ext.get("default_sprite"))
    if avatar_ref.lower() == "none":
        avatar_ref = ""
    if default_sprite_ref.lower() == "none":
        default_sprite_ref = ""

    rp_ext_norm = {
        "id": cid,
        "short_name": short_name,
        "full_name": full_name,
        "aliases": aliases,
        "subtitle": clean_text(rp_ext.get("subtitle")),
        "accent": clean_text(rp_ext.get("accent")) or "#a78bfa",
        "default_user_name": clean_text(rp_ext.get("default_user_name")),
        "folder": folder_name,
        "sprite_dir": sprite_dir,
        "extra_dirs": extra_dirs,
        "avatar": to_portable_sprite_ref(data_dir, avatar_ref) if avatar_ref else "",
        "default_sprite": to_portable_sprite_ref(data_dir, default_sprite_ref) if default_sprite_ref else "",
    }
    ext_in["antigravity_rp"] = rp_ext_norm

    # Clean standard V2/V3 fields (filtering ',,' placeholders)
    description = meaningful_text(d_in.get("description") if "description" in d_in else src.get("description"))
    personality = meaningful_text(d_in.get("personality") if "personality" in d_in else src.get("personality"))
    scenario = meaningful_text(d_in.get("scenario") if "scenario" in d_in else src.get("scenario"))
    first_mes = meaningful_text(d_in.get("first_mes") if "first_mes" in d_in else src.get("first_mes"))
    mes_example = meaningful_text(d_in.get("mes_example") if "mes_example" in d_in else src.get("mes_example"))
    creator_notes = meaningful_text(d_in.get("creator_notes") if "creator_notes" in d_in else src.get("creatorcomment"))
    system_prompt = meaningful_text(d_in.get("system_prompt"))
    post_history = meaningful_text(d_in.get("post_history_instructions"))
    creator = meaningful_text(d_in.get("creator"))
    char_ver = meaningful_text(d_in.get("character_version")) or "1.0"

    raw_alts = d_in.get("alternate_greetings")
    alt_greetings = [meaningful_text(g) for g in raw_alts if meaningful_text(g)] if isinstance(raw_alts, list) else []

    raw_tags = d_in.get("tags") if isinstance(d_in.get("tags"), list) else (src.get("tags") if isinstance(src.get("tags"), list) else [])
    tags = [clean_text(t) for t in raw_tags if clean_text(t)]

    # Worldbook handling: always store as a single consolidated entry when requested
    wb_raw = d_in.get("character_book")
    wb_name = wb_raw.get("name") if isinstance(wb_raw, dict) else "角色世界书"
    wb_text = extract_worldbook_text({"character_book": wb_raw}) if isinstance(wb_raw, dict) else ""
    if consolidate_worldbook or not isinstance(wb_raw, dict):
        char_book = make_single_entry_book(wb_text, name=meaningful_text(wb_name) or "角色世界书")
    else:
        char_book = wb_raw

    spec = clean_text(src.get("spec"))
    spec_version = clean_text(src.get("spec_version"))
    if spec not in ("chara_card_v2", "chara_card_v3"):
        spec = "chara_card_v2"
        spec_version = "2.0"
    elif not spec_version:
        spec_version = "3.0" if spec == "chara_card_v3" else "2.0"

    data_norm: Dict[str, Any] = {
        "name": name_raw,
        "description": description,
        "personality": personality,
        "scenario": scenario,
        "first_mes": first_mes,
        "mes_example": mes_example,
        "creator_notes": creator_notes,
        "system_prompt": system_prompt,
        "post_history_instructions": post_history,
        "alternate_greetings": alt_greetings,
        "tags": tags,
        "creator": creator,
        "character_version": char_ver,
        "character_book": char_book,
        "extensions": ext_in,
    }

    # Preserve extra V3 optional keys if present (e.g. group_only_greetings, assets, nickname)
    for extra_key in ("group_only_greetings", "assets", "nickname", "source", "creation_date", "modification_date"):
        if extra_key in d_in and extra_key not in data_norm:
            data_norm[extra_key] = d_in[extra_key]

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    create_date = clean_text(src.get("create_date")) or now_iso

    card: Dict[str, Any] = {
        "spec": spec,
        "spec_version": spec_version,
        "data": data_norm,
        # Top-level SillyTavern compatibility mirror fields
        "name": name_raw,
        "description": description,
        "personality": personality,
        "scenario": scenario,
        "first_mes": first_mes,
        "mes_example": mes_example,
        "creatorcomment": creator_notes,
        "avatar": "none",
        "tags": tags,
        "create_date": create_date,
    }
    return card


# ---------------------------------------------------------------------------
# Legacy migration & CRUD
# ---------------------------------------------------------------------------

def ensure_migrated(data_dir: Path) -> None:
    """
    One-time smooth migration from legacy <PLUGIN_DATA>/characters.json into
    <PLUGIN_DATA>/characters/<id>.json. Never deletes legacy characters.json.
    """
    cdir = characters_dir(data_dir)
    marker = cdir / ".migrated_v1"
    if marker.is_file():
        return

    legacy_path = data_dir / "characters.json"
    if legacy_path.is_file():
        legacy = _read_json(legacy_path, {"version": 1, "characters": []})
        existing_ids = {p.stem.lower() for p in cdir.glob("*.json")}
        for item in legacy.get("characters") or []:
            if not isinstance(item, dict):
                continue
            name = clean_text(item.get("name"))
            if not name:
                continue
            cid = clean_text(item.get("id")) or slugify_char_id(name, existing_ids)
            target_path = character_file_path(data_dir, cid)
            if target_path.is_file():
                existing_ids.add(cid.lower())
                continue
            full_name = clean_text(item.get("full_name")) or name
            folder = sanitize_folder_name(item.get("folder") or name)
            raw_card = {
                "spec": "chara_card_v2",
                "spec_version": "2.0",
                "data": {
                    "name": full_name,
                    "description": "",
                    "personality": "",
                    "scenario": "",
                    "first_mes": "",
                    "mes_example": "",
                    "creator_notes": "",
                    "system_prompt": "",
                    "post_history_instructions": "",
                    "alternate_greetings": [],
                    "tags": [],
                    "creator": "",
                    "character_version": "1.0",
                    "character_book": make_single_entry_book(""),
                    "extensions": {
                        "antigravity_rp": {
                            "id": cid,
                            "short_name": name,
                            "full_name": full_name,
                            "aliases": item.get("aliases") or [full_name, name],
                            "subtitle": clean_text(item.get("subtitle")),
                            "accent": clean_text(item.get("accent")) or "#a78bfa",
                            "default_user_name": "",
                            "folder": folder,
                            "sprite_dir": f"portraits/{folder}",
                            "extra_dirs": [str(p) for p in (item.get("extra_dirs") or []) if p],
                            "avatar": "",
                            "default_sprite": "",
                        }
                    },
                },
            }
            norm = normalize_card(raw_card, data_dir=data_dir, char_id=cid, existing_ids=existing_ids)
            _write_json_atomic(target_path, norm)
            existing_ids.add(cid.lower())

    try:
        marker.write_text(str(int(time.time())), encoding="utf-8")
    except Exception:
        pass


def load_card(data_dir: Path, char_id: str) -> Optional[Dict[str, Any]]:
    """Load and normalize a single character's V2/V3 JSON file by id (case-insensitive fallback)."""
    ensure_migrated(data_dir)
    key = clean_text(char_id)
    if not key:
        return None
    direct = character_file_path(data_dir, key)
    if direct.is_file():
        raw = _read_json(direct, None)
        if isinstance(raw, dict):
            return normalize_card(raw, data_dir=data_dir, char_id=direct.stem, consolidate_worldbook=False)

    # Case-insensitive / name fallback scan
    cdir = characters_dir(data_dir)
    low = key.lower()
    for fp in sorted(cdir.glob("*.json")):
        raw = _read_json(fp, None)
        if not isinstance(raw, dict):
            continue
        card = normalize_card(raw, data_dir=data_dir, char_id=fp.stem, consolidate_worldbook=False)
        rp = card["data"]["extensions"]["antigravity_rp"]
        candidates = {
            fp.stem.lower(),
            rp["id"].lower(),
            rp["short_name"].lower(),
            rp["full_name"].lower(),
            card["data"]["name"].lower(),
        }
        if low in candidates:
            return card
    return None


def save_card(
    data_dir: Path,
    card_payload: Dict[str, Any],
    char_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validate, normalize (consolidating character_book into a single entry),
    ensure its portrait directory exists, and atomically write characters/<id>.json.
    """
    ensure_migrated(data_dir)
    cdir = characters_dir(data_dir)
    existing_ids = {p.stem.lower() for p in cdir.glob("*.json")}
    norm = normalize_card(
        card_payload,
        data_dir=data_dir,
        char_id=char_id,
        existing_ids=existing_ids,
        consolidate_worldbook=True,
    )
    rp = norm["data"]["extensions"]["antigravity_rp"]
    cid = rp["id"]
    target_path = character_file_path(data_dir, cid)
    _write_json_atomic(target_path, norm)

    # Ensure primary portrait directory exists
    sd = Path(rp["sprite_dir"])
    primary_dir = sd if sd.is_absolute() else (data_dir / sd)
    primary_dir.mkdir(parents=True, exist_ok=True)
    return norm


def import_tavern_json(
    data_dir: Path,
    raw_json: Dict[str, Any],
    char_id: Optional[str] = None,
    short_name: str = "",
) -> Dict[str, Any]:
    """
    Import a SillyTavern V2/V3/V1 JSON dict into <PLUGIN_DATA>/characters/<id>.json.
    Consolidates multi-entry worldbooks into one entry, strips ',,' placeholders,
    and preserves all alternate_greetings and unknown ST extensions.
    """
    if not isinstance(raw_json, dict):
        raise ValueError("角色卡 JSON 必须为对象结构")

    payload = json.loads(json.dumps(raw_json))
    if isinstance(payload.get("data"), dict):
        data = payload["data"]
    else:
        data = payload
    ext = data.setdefault("extensions", {})
    if not isinstance(ext, dict):
        ext = {}
        data["extensions"] = ext
    rp = ext.setdefault("antigravity_rp", {})
    if not isinstance(rp, dict):
        rp = {}
        ext["antigravity_rp"] = rp

    if short_name:
        rp["short_name"] = clean_text(short_name)

    # If a character with the same name/id already exists and char_id wasn't forced,
    # preserve existing sprite_dir/extra_dirs/accent/subtitle when overwriting the same id.
    if char_id:
        existing = load_card(data_dir, char_id)
        if existing:
            old_rp = existing["data"]["extensions"]["antigravity_rp"]
            for k in ("short_name", "subtitle", "accent", "default_user_name", "folder", "sprite_dir", "extra_dirs", "avatar", "default_sprite"):
                if not rp.get(k) and old_rp.get(k):
                    rp[k] = old_rp[k]

    return save_card(data_dir, payload, char_id=char_id)


def delete_character(data_dir: Path, name_or_id: str) -> bool:
    """Delete <PLUGIN_DATA>/characters/<id>.json (never deletes portrait images on disk)."""
    ensure_migrated(data_dir)
    card = load_card(data_dir, name_or_id)
    if not card:
        return False
    cid = card["data"]["extensions"]["antigravity_rp"]["id"]
    fp = character_file_path(data_dir, cid)
    if fp.is_file():
        fp.unlink()
        return True
    return False


def build_ui_character_summary(
    card: Dict[str, Any],
    data_dir: Path,
    plugin_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Build the enriched character view dict consumed by detector.py, mcp_server.py,
    and ui/portrait_app.html. Maintains 100% backward compatibility with legacy keys
    (id, name, full_name, aliases, accent, subtitle, folder, folder_path, extra_dirs, portraits)
    while adding Chara Card V2 fields (description, worldbook, mes_example, greetings,
    default_user_name, avatar, default_sprite, token_estimate, card).
    """
    data = card["data"]
    rp = data["extensions"]["antigravity_rp"]
    primary_dir, portraits = scan_character_portraits(
        data_dir=data_dir,
        folder_name=rp["folder"],
        sprite_dir=rp["sprite_dir"],
        extra_dirs=rp.get("extra_dirs"),
        plugin_root=plugin_root,
    )

    search_dirs = [primary_dir] + [Path(d) for d in (rp.get("extra_dirs") or []) if d]
    default_path = resolve_sprite_path(data_dir, rp.get("default_sprite"), search_dirs=search_dirs)
    avatar_path = resolve_sprite_path(data_dir, rp.get("avatar"), search_dirs=search_dirs) or default_path

    default_filename = default_path.name if default_path else (portraits[0]["filename"] if portraits else "")
    avatar_filename = avatar_path.name if avatar_path else default_filename

    greetings = get_greetings(card)
    wb_text = extract_worldbook_text(card)
    tok = estimate_card_static_tokens(card)

    return {
        # Legacy-compatible keys
        "id": rp["id"],
        "name": rp["short_name"] or data["name"],
        "full_name": rp["full_name"] or data["name"],
        "aliases": rp["aliases"],
        "accent": rp["accent"],
        "subtitle": rp["subtitle"],
        "folder": rp["folder"],
        "folder_path": str(primary_dir),
        "extra_dirs": list(rp.get("extra_dirs") or []),
        "portraits": portraits,
        # New Chara Card V2 keys
        "spec": card.get("spec", "chara_card_v2"),
        "spec_version": card.get("spec_version", "2.0"),
        "sprite_dir": rp["sprite_dir"],
        "avatar": rp.get("avatar") or "",
        "avatar_filename": avatar_filename,
        "default_sprite": rp.get("default_sprite") or "",
        "default_sprite_filename": default_filename,
        "default_user_name": rp.get("default_user_name") or "",
        "description": data.get("description") or "",
        "personality": data.get("personality") or "",
        "scenario": data.get("scenario") or "",
        "worldbook": wb_text,
        "worldbook_name": (data.get("character_book") or {}).get("name") or "角色世界书",
        "mes_example": data.get("mes_example") or "",
        "system_prompt": data.get("system_prompt") or "",
        "greetings": greetings,
        "first_mes": data.get("first_mes") or "",
        "alternate_greetings": list(data.get("alternate_greetings") or []),
        "has_card_content": bool(
            meaningful_text(data.get("description"))
            or meaningful_text(wb_text)
            or greetings
        ),
        "token_estimate": tok,
    }


def list_characters(
    data_dir: Path,
    plugin_root: Optional[Path] = None,
    include_auto_discovered_folders: bool = True,
) -> List[Dict[str, Any]]:
    """
    List all characters from <PLUGIN_DATA>/characters/*.json (after ensuring legacy
    migration), plus auto-discover any orphan folders under <PLUGIN_DATA>/portraits/.
    """
    ensure_migrated(data_dir)
    cdir = characters_dir(data_dir)
    p_root = portraits_root(data_dir)

    items: List[Dict[str, Any]] = []
    seen_ids = set()
    seen_folders = set()

    for fp in sorted(cdir.glob("*.json"), key=lambda p: p.name.lower()):
        raw = _read_json(fp, None)
        if not isinstance(raw, dict):
            continue
        card = normalize_card(raw, data_dir=data_dir, char_id=fp.stem, consolidate_worldbook=False)
        summary = build_ui_character_summary(card, data_dir=data_dir, plugin_root=plugin_root)
        items.append(summary)
        seen_ids.add(summary["id"].lower())
        seen_folders.add(summary["folder"].lower())

    if include_auto_discovered_folders and p_root.is_dir():
        for sub in sorted(p_root.iterdir(), key=lambda p: p.name.lower()):
            if not sub.is_dir() or sub.name.startswith("."):
                continue
            if sub.name.lower() in seen_folders or sub.name.lower() in seen_ids:
                continue
            seen_folders.add(sub.name.lower())
            pseudo = normalize_card(
                {
                    "spec": "chara_card_v2",
                    "spec_version": "2.0",
                    "data": {
                        "name": sub.name,
                        "extensions": {
                            "antigravity_rp": {
                                "id": sub.name,
                                "short_name": sub.name,
                                "full_name": sub.name,
                                "aliases": [sub.name],
                                "folder": sub.name,
                                "sprite_dir": f"portraits/{sub.name}",
                            }
                        },
                    },
                },
                data_dir=data_dir,
                char_id=sub.name,
            )
            items.append(build_ui_character_summary(pseudo, data_dir=data_dir, plugin_root=plugin_root))

    return items


def upsert_character_from_fields(
    data_dir: Path,
    name: str,
    char_id: Optional[str] = None,
    full_name: str = "",
    aliases: Optional[List[str]] = None,
    subtitle: str = "",
    accent: str = "",
    default_user_name: Optional[str] = None,
    folder: str = "",
    sprite_dir: str = "",
    extra_dirs: Optional[List[str]] = None,
    avatar: Optional[str] = None,
    default_sprite: Optional[str] = None,
    description: Optional[str] = None,
    personality: Optional[str] = None,
    scenario: Optional[str] = None,
    worldbook: Optional[str] = None,
    worldbook_name: Optional[str] = None,
    mes_example: Optional[str] = None,
    system_prompt: Optional[str] = None,
    greetings: Optional[List[str]] = None,
    default_greeting_index: int = 0,
    merge_aliases: bool = True,
    merge_extra_dirs: bool = True,
) -> Dict[str, Any]:
    """
    Create or update a character V2 JSON from flat form/CLI fields.
    Fields passed as None preserve existing values when updating an existing card.
    """
    ensure_migrated(data_dir)
    clean_name = clean_text(name)
    if not clean_name:
        raise ValueError("角色名不能为空")

    existing = load_card(data_dir, char_id) if char_id else load_card(data_dir, clean_name)
    if existing is not None:
        card = json.loads(json.dumps(existing))
        data = card["data"]
        rp = data["extensions"]["antigravity_rp"]
        cid = rp["id"]
    else:
        existing_ids = {p.stem.lower() for p in characters_dir(data_dir).glob("*.json")}
        cid = clean_text(char_id) or slugify_char_id(clean_name, existing_ids=existing_ids)
        init_folder = sanitize_folder_name(folder or clean_name)
        card = normalize_card(
            {
                "spec": "chara_card_v2",
                "spec_version": "2.0",
                "data": {
                    "name": clean_text(full_name) or clean_name,
                    "extensions": {
                        "antigravity_rp": {
                            "id": cid,
                            "short_name": clean_name,
                            "full_name": clean_text(full_name) or clean_name,
                            "folder": init_folder,
                            "sprite_dir": f"portraits/{init_folder}",
                        }
                    },
                },
            },
            data_dir=data_dir,
            char_id=cid,
        )
        data = card["data"]
        rp = data["extensions"]["antigravity_rp"]

    clean_full = clean_text(full_name)
    rp["short_name"] = clean_name
    if clean_full:
        rp["full_name"] = clean_full
        data["name"] = clean_full
    elif not existing:
        rp["full_name"] = clean_name
        data["name"] = clean_name

    if aliases is not None:
        clean_aliases = [clean_text(a) for a in aliases if clean_text(a)]
        base_list = (rp.get("aliases") or []) if merge_aliases and existing else []
        rp["aliases"] = list(dict.fromkeys(
            ([rp["full_name"]] if rp.get("full_name") else [])
            + [rp["short_name"]]
            + base_list
            + clean_aliases
        ))
    elif not rp.get("aliases"):
        rp["aliases"] = list(dict.fromkeys([x for x in (rp.get("full_name"), rp.get("short_name")) if x]))

    if subtitle:
        rp["subtitle"] = clean_text(subtitle)
    elif existing is None:
        rp["subtitle"] = clean_text(subtitle)

    if accent:
        rp["accent"] = clean_text(accent)

    if default_user_name is not None:
        rp["default_user_name"] = clean_text(default_user_name)

    if folder:
        rp["folder"] = sanitize_folder_name(folder)
        if not sprite_dir:
            rp["sprite_dir"] = f"portraits/{rp['folder']}"
    if sprite_dir:
        rp["sprite_dir"] = to_portable_sprite_ref(data_dir, sprite_dir)

    if extra_dirs is not None:
        clean_extra = [clean_text(d) for d in extra_dirs if clean_text(d)]
        if merge_extra_dirs and existing:
            rp["extra_dirs"] = list(dict.fromkeys((rp.get("extra_dirs") or []) + clean_extra))
        else:
            rp["extra_dirs"] = list(dict.fromkeys(clean_extra))

    if avatar is not None:
        rp["avatar"] = to_portable_sprite_ref(data_dir, avatar) if clean_text(avatar) else ""
    if default_sprite is not None:
        rp["default_sprite"] = to_portable_sprite_ref(data_dir, default_sprite) if clean_text(default_sprite) else ""

    if description is not None:
        data["description"] = meaningful_text(description)
    if personality is not None:
        data["personality"] = meaningful_text(personality)
    if scenario is not None:
        data["scenario"] = meaningful_text(scenario)
    if mes_example is not None:
        data["mes_example"] = meaningful_text(mes_example)
    if system_prompt is not None:
        data["system_prompt"] = meaningful_text(system_prompt)
    if worldbook is not None:
        wb_title = worldbook_name or (data.get("character_book") or {}).get("name") or "角色世界书"
        data["character_book"] = make_single_entry_book(worldbook, name=wb_title)
    if greetings is not None:
        set_greetings(card, greetings, default_index=default_greeting_index)

    saved = save_card(data_dir, card, char_id=cid)
    return build_ui_character_summary(saved, data_dir=data_dir)

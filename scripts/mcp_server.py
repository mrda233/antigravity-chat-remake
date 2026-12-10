# -*- coding: utf-8 -*-
"""
Zero-dependency stdio MCP Server for antigravity-roleplay-helper (SEP-1865 MCP App).

Serves the lightweight side-pane (aux_pane) RP portrait viewer with per-conversation
isolation, isolated PLUGIN_DATA storage, and zero model token overhead.
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import detector  # noqa: E402

APP_URI = "ui://roleplay-helper/portrait.html"
SERVER_INFO = {"name": "antigravity-roleplay-helper", "version": "1.0.0"}


def _send(msg: Dict[str, Any]) -> None:
    line = json.dumps(msg, ensure_ascii=False)
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def _result(req_id: Any, result: Dict[str, Any]) -> None:
    _send({"jsonrpc": "2.0", "id": req_id, "result": result})


def _error(req_id: Any, code: int, message: str) -> None:
    _send({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})


class PortraitServer:
    def __init__(self, plugin_root: Path, data_dir: Path) -> None:
        self.plugin_root = plugin_root
        self.data_dir = data_dir
        self.html_path = plugin_root / "ui" / "portrait_app.html"

    def _build_state(self, session_override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        characters = detector.load_character_library(self.plugin_root, self.data_dir)
        active = session_override if session_override is not None else detector.load_active_session(self.data_dir)
        conv_id = (active.get("conversation_id") or "").strip() or None
        prefs = detector.load_prefs(self.data_dir, conversation_id=conv_id)
        return {
            "active_session": active,
            "characters": characters,
            "prefs": prefs,
            "portraits_root": str(self.data_dir / "portraits"),
        }

    def _find_character(self, char_id: str) -> Optional[Dict[str, Any]]:
        for ch in detector.load_character_library(self.plugin_root, self.data_dir):
            if ch["id"] == char_id or ch["name"] == char_id:
                return ch
        return None

    def _extract_conv_id(self, obj: Any) -> Optional[str]:
        if not obj:
            return None
        uuid_re = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
        if isinstance(obj, str):
            m = uuid_re.search(obj)
            return m.group(0).lower() if m else None
        if isinstance(obj, dict):
            for k in ("conversationId", "conversation_id", "cascadeId", "cascade_id", "sessionId", "session_id"):
                if k in obj:
                    found = self._extract_conv_id(obj[k])
                    if found:
                        return found
            for v in obj.values():
                found = self._extract_conv_id(v)
                if found:
                    return found
        elif isinstance(obj, list):
            for item in obj:
                found = self._extract_conv_id(item)
                if found:
                    return found
        return None

    def _resolve_session_from_context(self, meta: Any = None, host_context: Any = None) -> Optional[Dict[str, Any]]:
        try:
            conv_id = self._extract_conv_id(meta) or self._extract_conv_id(host_context)
            if conv_id:
                return detector.resolve_conversation_session(
                    conversation_id=conv_id,
                    transcript_path=None,
                    last_user_input=None,
                    plugin_root=self.plugin_root,
                    data_dir=self.data_dir,
                    write_active=False,
                )
        except Exception:
            pass
        return None

    def tool_open_rp_portrait(self, args: Dict[str, Any], meta: Any = None) -> Dict[str, Any]:
        tab_session = self._resolve_session_from_context(meta=meta, host_context=args.get("hostContext"))
        state = self._build_state(session_override=tab_session)
        active = state["active_session"]
        if active.get("is_rp") and active.get("character_name"):
            summary = f"RP 立绘面板已就绪（当前识别角色：{active['character_name']}）。"
        else:
            summary = "RP 立绘面板已就绪（当前为普通对话，立绘默认隐藏）。"
        return {
            "content": [{"type": "text", "text": summary}],
            "structuredContent": state,
        }

    def tool_get_state(self, args: Dict[str, Any], meta: Any = None) -> Dict[str, Any]:
        tab_session = self._resolve_session_from_context(meta=meta, host_context=args.get("hostContext"))
        state = self._build_state(session_override=tab_session)
        return {
            "content": [{"type": "text", "text": "ok"}],
            "structuredContent": state,
        }

    def tool_get_portrait_image(self, args: Dict[str, Any]) -> Dict[str, Any]:
        char_id = str(args.get("character_id") or "").strip()
        filename = str(args.get("filename") or "").strip()
        ch = self._find_character(char_id)
        if not ch:
            return {
                "content": [{"type": "text", "text": "character_not_found"}],
                "structuredContent": {"dataUrl": None, "filename": None},
            }

        target = None
        for item in ch["portraits"]:
            if not filename or item["filename"] == filename:
                target = item
                break

        if not target or not os.path.isfile(target["path"]):
            return {
                "content": [{"type": "text", "text": "no_portrait"}],
                "structuredContent": {"dataUrl": None, "filename": None},
            }

        raw = Path(target["path"]).read_bytes()
        ext = Path(target["path"]).suffix.lower()
        if ext in (".jpg", ".jpeg", ".jfif"):
            mime = "image/jpeg"
        elif ext == ".webp":
            mime = "image/webp"
        elif ext == ".png":
            mime = "image/png"
        elif ext == ".gif":
            mime = "image/gif"
        elif ext == ".avif":
            mime = "image/avif"
        else:
            mime, _ = mimetypes.guess_type(target["path"])
            if not mime or not mime.startswith("image/"):
                mime = "image/png"

        b64 = base64.b64encode(raw).decode("ascii")
        return {
            "content": [{"type": "text", "text": target["filename"]}],
            "structuredContent": {
                "dataUrl": f"data:{mime};base64,{b64}",
                "filename": target["filename"],
                "label": target["label"],
                "size": len(raw),
            },
        }

    def tool_upload_portrait(self, args: Dict[str, Any], meta: Any = None) -> Dict[str, Any]:
        char_id = str(args.get("character_id") or "").strip()
        filename = str(args.get("filename") or "portrait.png").strip()
        data_url = str(args.get("dataUrl") or "").strip()
        conv_id = self._extract_conv_id(meta) or self._extract_conv_id(args.get("conversation_id"))

        ch = self._find_character(char_id)
        if not ch:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"未找到角色：{char_id}"}],
            }

        m = re.match(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", data_url, re.S)
        if not m:
            return {
                "isError": True,
                "content": [{"type": "text", "text": "无效的图片数据格式"}],
            }

        mime, b64_body = m.group(1), m.group(2)
        raw = base64.b64decode(b64_body)
        if len(raw) > 8 * 1024 * 1024:
            return {
                "isError": True,
                "content": [{"type": "text", "text": "图片超过 8MB 上限，请压缩后再导入"}],
            }

        safe_name = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", Path(filename).name).strip()
        if not safe_name:
            ext = mimetypes.guess_extension(mime) or ".png"
            safe_name = f"portrait{ext}"
        if Path(safe_name).suffix.lower() not in detector.IMAGE_EXTS:
            ext = mimetypes.guess_extension(mime) or ".png"
            if ext == ".jpe":
                ext = ".jpg"
            safe_name = f"{safe_name}{ext}"

        dest_dir = Path(ch["folder_path"])
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / safe_name
        dest_path.write_bytes(raw)

        detector.save_prefs(
            self.data_dir,
            {"selected_portrait": {ch["id"]: safe_name}},
            conversation_id=conv_id,
        )
        tab_session = self._resolve_session_from_context(meta=meta) if conv_id else None
        state = self._build_state(session_override=tab_session)
        return {
            "content": [{"type": "text", "text": f"已导入立绘：{safe_name}"}],
            "structuredContent": {
                "saved_filename": safe_name,
                "saved_path": str(dest_path),
                "state": state,
            },
        }

    def tool_save_prefs(self, args: Dict[str, Any], meta: Any = None) -> Dict[str, Any]:
        conv_id = self._extract_conv_id(meta) or self._extract_conv_id((args or {}).get("conversation_id"))
        prefs = detector.save_prefs(self.data_dir, args or {}, conversation_id=conv_id)
        return {
            "content": [{"type": "text", "text": "prefs_saved"}],
            "structuredContent": {"prefs": prefs},
        }

    def tool_add_character(self, args: Dict[str, Any], meta: Any = None) -> Dict[str, Any]:
        name = str((args or {}).get("name") or "").strip()
        if not name:
            return {
                "isError": True,
                "content": [{"type": "text", "text": "请输入角色简称"}],
            }
        raw_aliases = (args or {}).get("aliases")
        if isinstance(raw_aliases, str):
            aliases = [x.strip() for x in raw_aliases.replace("，", ",").split(",") if x.strip()]
        elif isinstance(raw_aliases, list):
            aliases = [str(x).strip() for x in raw_aliases if str(x).strip()]
        else:
            aliases = []

        extra_dir = str((args or {}).get("extra_dir") or "").strip()
        extra_dirs = [extra_dir] if extra_dir else []

        created = detector.upsert_character(
            data_dir=self.data_dir,
            name=name,
            full_name=str((args or {}).get("full_name") or "").strip(),
            aliases=aliases,
            subtitle=str((args or {}).get("subtitle") or "").strip(),
            accent=str((args or {}).get("accent") or "").strip(),
            extra_dirs=extra_dirs,
        )
        conv_id = self._extract_conv_id(meta) or self._extract_conv_id((args or {}).get("conversation_id"))
        tab_session = self._resolve_session_from_context(meta=meta) if conv_id else None
        state = self._build_state(session_override=tab_session)
        return {
            "content": [{"type": "text", "text": f"已添加角色：{created['name']}"}],
            "structuredContent": {
                "character": created,
                "state": state,
            },
        }

    def tool_open_portraits_folder(self, args: Dict[str, Any]) -> Dict[str, Any]:
        char_id = str(args.get("character_id") or "").strip()
        ch = self._find_character(char_id) if char_id else None
        target_dir = Path(ch["folder_path"]) if ch else (self.data_dir / "portraits")
        target_dir.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(target_dir))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target_dir)])
            else:
                subprocess.Popen(["xdg-open", str(target_dir)])
            return {
                "content": [{"type": "text", "text": f"opened: {target_dir}"}],
                "structuredContent": {"opened": True, "path": str(target_dir)},
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": str(e)}],
                "structuredContent": {"opened": False, "path": str(target_dir)},
            }

    def handle_request(self, msg: Dict[str, Any]) -> None:
        req_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}

        if req_id is None:
            return

        if method == "initialize":
            proto = params.get("protocolVersion") or "2025-03-26"
            _result(req_id, {
                "protocolVersion": proto,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": SERVER_INFO,
            })
            return

        if method == "ping":
            _result(req_id, {})
            return

        if method == "resources/list":
            _result(req_id, {
                "resources": [
                    {
                        "uri": APP_URI,
                        "name": "RP 立绘看板",
                        "description": "Lightweight side-pane character portrait display for roleplay chats.",
                        "mimeType": "text/html;profile=mcp-app",
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            })
            return

        if method == "resources/read":
            uri = params.get("uri")
            if uri != APP_URI:
                _error(req_id, -32602, f"Unknown resource URI: {uri}")
                return
            if not self.html_path.is_file():
                _error(req_id, -32603, f"UI HTML not found: {self.html_path}")
                return
            html_text = self.html_path.read_text(encoding="utf-8")
            _result(req_id, {
                "contents": [
                    {
                        "uri": APP_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": html_text,
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            })
            return

        if method == "tools/list":
            _result(req_id, {
                "tools": [
                    {
                        "name": "open_rp_portrait",
                        "title": "RP 立绘",
                        "description": "Open the RP character portrait side pane.",
                        "inputSchema": {"type": "object", "properties": {}},
                        "_meta": {
                            "ui": {"resourceUri": APP_URI},
                            "com.google.antigravity/ui": {
                                "entrypoints": [
                                    {"type": "aux_pane", "title": "RP 立绘"}
                                ]
                            },
                        },
                    },
                    {
                        "name": "get_state",
                        "title": "Get Portrait State",
                        "description": "Internal app tool: fetch active RP detection state and character library.",
                        "inputSchema": {"type": "object", "properties": {}},
                        "_meta": {"ui": {"visibility": ["app"]}},
                    },
                    {
                        "name": "get_portrait_image",
                        "title": "Get Portrait Image",
                        "description": "Internal app tool: load a local portrait image as a data URI.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "character_id": {"type": "string"},
                                "filename": {"type": "string"},
                            },
                        },
                        "_meta": {"ui": {"visibility": ["app"]}},
                    },
                    {
                        "name": "upload_portrait",
                        "title": "Upload Portrait Image",
                        "description": "Internal app tool: save an uploaded portrait image into the character folder.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "character_id": {"type": "string"},
                                "filename": {"type": "string"},
                                "dataUrl": {"type": "string"},
                                "conversation_id": {"type": "string"},
                            },
                            "required": ["character_id", "filename", "dataUrl"],
                        },
                        "_meta": {"ui": {"visibility": ["app"]}},
                    },
                    {
                        "name": "save_prefs",
                        "title": "Save Portrait Preferences",
                        "description": "Internal app tool: persist per-conversation display preferences.",
                        "inputSchema": {"type": "object", "properties": {}},
                        "_meta": {"ui": {"visibility": ["app"]}},
                    },
                    {
                        "name": "add_character",
                        "title": "Add Portrait Character",
                        "description": "Internal app tool: create or update a character in the local portrait library.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "full_name": {"type": "string"},
                                "aliases": {"type": "string"},
                                "subtitle": {"type": "string"},
                                "accent": {"type": "string"},
                                "extra_dir": {"type": "string"},
                                "conversation_id": {"type": "string"},
                            },
                            "required": ["name"],
                        },
                        "_meta": {"ui": {"visibility": ["app"]}},
                    },
                    {
                        "name": "open_portraits_folder",
                        "title": "Open Portraits Folder",
                        "description": "Internal app tool: open the local portraits folder in the OS file manager.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "character_id": {"type": "string"},
                            },
                        },
                        "_meta": {"ui": {"visibility": ["app"]}},
                    },
                ]
            })
            return

        if method == "tools/call":
            name = params.get("name", "")
            args = params.get("arguments") or {}
            meta = params.get("_meta")
            dispatch = {
                "open_rp_portrait": lambda a: self.tool_open_rp_portrait(a, meta=meta),
                "get_state": lambda a: self.tool_get_state(a, meta=meta),
                "get_portrait_image": self.tool_get_portrait_image,
                "upload_portrait": lambda a: self.tool_upload_portrait(a, meta=meta),
                "save_prefs": lambda a: self.tool_save_prefs(a, meta=meta),
                "add_character": lambda a: self.tool_add_character(a, meta=meta),
                "open_portraits_folder": self.tool_open_portraits_folder,
            }
            handler = dispatch.get(name)
            if not handler:
                _error(req_id, -32601, f"Unknown tool: {name}")
                return
            try:
                res = handler(args)
                _result(req_id, res)
            except Exception as e:
                _result(req_id, {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Tool error: {e}"}],
                })
            return

        _error(req_id, -32601, f"Method not found: {method}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plugin-root", default=None)
    parser.add_argument("--data-dir", default=None)
    args, _ = parser.parse_known_args()

    plugin_root, data_dir = detector.get_paths(args.plugin_root, args.data_dir)
    server = PortraitServer(plugin_root, data_dir)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        server.handle_request(msg)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
Zero-token PreInvocation lifecycle hook for antigravity-roleplay-helper.

Runs ONLY at invocationNum == 0 (start of a user turn), detects whether the
active conversation is a roleplay chat matching the user's character library,
updates active_session.json, and returns {} so 0 tokens enter model context.
"""

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import detector  # noqa: E402


def main() -> None:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        print("{}")
        return

    if payload.get("invocationNum", 0) != 0:
        print("{}")
        return

    conv_id = (payload.get("conversationId") or "").strip()
    if not conv_id:
        print("{}")
        return

    try:
        plugin_root, data_dir = detector.get_paths()
        detector.update_session_state(
            conversation_id=conv_id,
            transcript_path=payload.get("transcriptPath"),
            last_user_input=payload.get("lastUserInput"),
            plugin_root=plugin_root,
            data_dir=data_dir,
        )
    except Exception:
        pass

    print("{}")


if __name__ == "__main__":
    main()

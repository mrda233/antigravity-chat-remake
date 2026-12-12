# -*- coding: utf-8 -*-
"""
CLI helper for managing the antigravity-roleplay-helper character library.
User data is stored in the isolated PLUGIN_DATA directory (never inside the git repo).
"""

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import detector  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage Roleplay Helper character portrait library")
    parser.add_argument("--list", action="store_true", help="List all characters in the library")
    parser.add_argument("--add", action="store_true", help="Add or update a character")
    parser.add_argument("--remove", metavar="NAME_OR_ID", help="Remove character entry from characters.json (keeps image files)")
    parser.add_argument("--name", default="", help="Character short name (required for --add)")
    parser.add_argument("--full-name", default="", help="Character full name")
    parser.add_argument("--aliases", default="", help="Comma-separated recognition aliases")
    parser.add_argument("--subtitle", default="", help="Subtitle displayed on nameplate")
    parser.add_argument("--accent", default="", help="Hex accent color (e.g. #a78bfa)")
    parser.add_argument("--folder", default="", help="Subfolder name under portraits/ (defaults to --name)")
    parser.add_argument("--extra-dir", action="append", default=[], help="External portrait directory to mount (repeatable)")
    parser.add_argument("--default-user", default=None, help="Default player/user name for Volume-1 startup packs")
    parser.add_argument("--data-dir", default=None, help="Optional override for plugin data directory")
    args = parser.parse_args()

    plugin_root, data_dir = detector.get_paths(data_dir=args.data_dir)

    if args.list:
        chars = detector.load_character_library(plugin_root, data_dir)
        summary = [
            {
                "id": c["id"],
                "name": c["name"],
                "full_name": c["full_name"],
                "aliases": c["aliases"],
                "subtitle": c["subtitle"],
                "accent": c["accent"],
                "folder_path": c["folder_path"],
                "extra_dirs": c["extra_dirs"],
                "default_user_name": c.get("default_user_name", ""),
                "has_card_content": bool(c.get("has_card_content")),
                "greetings_count": len(c.get("greetings") or []),
                "portrait_count": len(c["portraits"]),
                "portraits": [p["filename"] for p in c["portraits"]],
            }
            for c in chars
        ]
        print(json.dumps({"data_dir": str(data_dir), "characters": summary}, ensure_ascii=False, indent=2))
        return

    if args.remove:
        ok = detector.remove_character(data_dir, args.remove)
        print(json.dumps({"removed": ok, "target": args.remove, "data_dir": str(data_dir)}, ensure_ascii=False))
        return

    if args.add:
        if not args.name.strip():
            print("Error: --name is required with --add", file=sys.stderr)
            sys.exit(1)
        aliases = [x.strip() for x in args.aliases.replace("，", ",").split(",") if x.strip()] if args.aliases else []
        created = detector.upsert_character(
            data_dir=data_dir,
            name=args.name,
            full_name=args.full_name,
            aliases=aliases,
            subtitle=args.subtitle,
            accent=args.accent,
            folder=args.folder,
            extra_dirs=args.extra_dir,
            default_user_name=args.default_user,
        )
        print(json.dumps({"ok": True, "data_dir": str(data_dir), "character": created}, ensure_ascii=False, indent=2))
        return

    parser.print_help()


if __name__ == "__main__":
    main()

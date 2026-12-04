# antigravity-chat-remake

Generate low-token, high-fidelity roleplay continuation startup packs (`.txt`) for Antigravity and SillyTavern chats — pure Python standard library, zero external dependencies.

## Features
- **Dual Modes**:
  - **Mode 1 (Native)**: Directly parses Antigravity local conversations (`transcript_full.jsonl` / `.db`) and sniffs Turn-1 `@`-referenced worldbooks, character cards, user personas, or previous remake packs (ignoring standalone example-dialogue files).
  - **Mode 2 (External)**: Imports `.txt` and `.md` chat logs from Antigravity novel exports, SillyTavern `.txt` exports (`锦 明日海: ...` with spaces supported), and Markdown chat logs.
- **Dynamic Style Auto-Detection**: Automatically detects 1st-person vs 3rd-person POV, narration wrapper (`（...）` vs `*...*` vs plain prose), median length, paragraph density, and dialogue ratio — never hardcoding one character's style onto another.
- **Image-Turn Awareness & Motif Extraction**: Widens AI head snippets on image-bearing turns to preserve outfit/visual descriptions, and extracts mid-paragraph quoted/bolded inside jokes.
- **Infinite Rolling Memory (`--rolling` ON by default, `--no-rolling` to disable)**:
  - **Meme/Motif Upsert**: Keeps unchanged memes intact, deduplicates repeats, appends evolutions.
  - **Milestone-Tiered Compression**: Compresses older volumes into high-signal milestones (≤300–500 chars/vol) while keeping the latest volume detailed and dropping mundane filler.

## Directory Structure
```text
antigravity-chat-remake/
├── SKILL.md
├── README.md
├── LICENSE
├── .gitignore
├── templates/
│   └── startup_pack.xml.tmpl
└── scripts/
    ├── remake_chat.py
    ├── adapters.py
    └── analyzer.py
```

## Quick CLI Usage
```bash
# List / search local Antigravity conversations
python -X utf8 scripts/remake_chat.py --list
python -X utf8 scripts/remake_chat.py --search "御园莓华"

# Mode 1: Prepare from Antigravity conversation
python -X utf8 scripts/remake_chat.py --prepare --title "御园莓华" --worldbook "世界书.txt" --card "角色设定.txt"

# Mode 2: Prepare from external SillyTavern / Antigravity .txt or .md
python -X utf8 scripts/remake_chat.py --prepare --input "chat.txt" --worldbook "世界书.txt" --card "角色设定.txt"

# Assemble final startup pack to Desktop/Antigravity_Remakes/
python -X utf8 scripts/remake_chat.py --assemble --manifest "<workdir>/manifest.json" --summary-json "<workdir>/summary.json"
```

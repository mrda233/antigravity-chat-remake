---
name: rp-portrait-manager
description: "Add, update, list, or remove characters and mount external portrait folders in the antigravity-roleplay-helper side-pane character library via natural language."
---

# RP Portrait Character Library Manager

Manage the local character library for the `antigravity-roleplay-helper` side-pane plugin. User character definitions (`characters.json`) and portrait images (`portraits/<name>/`) are stored in the plugin's isolated persistent data directory (`PLUGIN_DATA`), completely separated from the plugin's source repository.

## When to Trigger
Trigger this skill whenever the user asks to:
- "给立绘插件加个角色 / 把某个角色加进立绘角色库 / 新增立绘角色"
- "给某个角色挂载立绘文件夹 / 把本地目录加到角色立绘里"
- "看看立绘角色库里现在有哪些角色 / 修改角色别名或副标题"
- "从立绘角色库里移除某个角色"
- "Add, update, list, or remove a character in the RP portrait library"

## Execution (Zero Environment Probing)

Locate `scripts/run_python.cmd` and `scripts/manage_characters.py` two levels above this `SKILL.md` (inside the plugin root's `scripts/` directory). Never probe PATH or run `where python`.

### 1. List current characters & portrait counts
- **Windows**:
  ```powershell
  cmd /d /c "<plugin_root>\scripts\run_python.cmd" "<plugin_root>\scripts\manage_characters.py" --list
  ```
- **macOS / Linux**:
  ```bash
  python3 -X utf8 "<plugin_root>/scripts/manage_characters.py" --list
  ```

### 2. Add or update a character (creates `portraits/<name>/` in `PLUGIN_DATA` automatically)
```powershell
cmd /d /c "<plugin_root>\scripts\run_python.cmd" "<plugin_root>\scripts\manage_characters.py" --add --name "<简称>" --full-name "<全名>" --aliases "<别名1,别名2>" --subtitle "<副标题>" --accent "#a78bfa"
```
- `--full-name`, `--aliases`, `--subtitle`, `--accent`, `--folder`, and `--extra-dir` are all optional.
- To mount an existing external image directory without copying files, pass `--extra-dir "<local_dir_path>"` (repeatable).
- Running `--add` on an existing character merges aliases, updates metadata, and appends any new `extra_dirs` without losing existing settings.

### 3. Remove a character entry (never deletes image files on disk)
```powershell
cmd /d /c "<plugin_root>\scripts\run_python.cmd" "<plugin_root>\scripts\manage_characters.py" --remove "<角色名或ID>"
```

## After Updating
- Changes take effect **immediately** in the `RP 立绘` side pane (no restart required).
- Always report back to the user with:
  1. The character's name, aliases, and a clickable `file://` link to its portrait directory;
  2. Any external `extra_dirs` mounted;
  3. A reminder that images can be dropped into that folder or dragged directly onto the `RP 立绘` side pane.

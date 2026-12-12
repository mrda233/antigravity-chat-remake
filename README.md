[简体中文](#简体中文) | [English](#english)

# 简体中文

## Antigravity Roleplay Helper（反重力角色扮演全能插件）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.x-blue.svg)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen.svg)](#安装指南)

**`antigravity-roleplay-helper`** 是一个专为 **Google Antigravity** 打造的一体化角色扮演（Roleplay）原生插件，将「**低 Token 换卷续写启动包（Remake）**」与「**0 Token 自动识别侧边栏角色立绘看板（RP 立绘）**」合并为单一插件包——跑 RP 时开一个开关全就绪，纯开发时一个开关全静默。

> 与姊妹项目 [antigravity-chat-exporter-novel](https://github.com/mrda233/antigravity-chat-exporter-novel) 的定位区分：
> - **`antigravity-chat-exporter-novel`**（独立项目）：专注 **长对话归档与电子书/墨水屏阅读**（MD / 小说 TXT / EPUB），通用所有对话；
> - **`antigravity-roleplay-helper`**（本项目）：专注 **角色扮演体验闭环**（低消耗换卷续写 + 侧边栏角色立绘 + 自然语言角色库管理，纯 Python 标准库零第三方依赖）。

---

### 核心功能

#### 模块一：长对话换卷重开（`roleplay-remake` Skill）
当角色扮演聊到 35–100 轮、上下文飙升到 100k–170k tokens 导致额度消耗过大时，将超长对话无损压缩为 **5k–10k tokens 的 6 层 XML 续写启动包（`.txt`）**：
- **双模式输入**：
  - **模式一（Native）**：直读本地 Antigravity 日志（`transcript_full.jsonl` / `.db`），仅在首轮自动嗅探 `@` 引用的世界书、角色卡、玩家人设与旧启动包 XML（自动忽略独立 `对话示例` 文件）；
  - **模式二（External）**：支持导入 `.txt` / `.md`（含 **SillyTavern 酒馆导出 `.txt`**、小说导出 `.txt` 与 Markdown 对话，支持带空格角色名且忽略空格差异）。
- **两段式省 Token + 动态文风锁死**：本地脚本先将原文压成 ≤2.4 万字简报（`brief.md`）喂给模型总结，再无损焊合静态设定与末尾清洁原文；剥离台词后自动探测人称、排版风格、字数与段落密度；插图轮放宽 AI 头部截取并抽取中段高频梗。
- **无限滚动续写（默认开启，`--no-rolling` 可关）**：第 3 卷起早期卷自动压成 ≤300–500 字核心里程碑（去流水账），梗词典采用 Upsert 增量去重合并。

#### 模块二：0 Token 侧边栏立绘看板（MCP App + Lifecycle Hook）
完全不改动主聊天区 DOM 与流式输出，仅在右侧辅助边栏（`aux_pane`）提供一个清爽的 Galgame 风格立绘面板：
- **0 Token 本地自动识别**：内置轻量 `PreInvocation` Hook + 按标签页独立的对话 ID 解析（同时兼容 `transcript_full.jsonl` 与早期 `.db` 历史对话），根据首轮开场指令 / XML 启动包特征自动识别 RP 对话并匹配角色库；普通开发对话与启动包生成对话自动隐藏，绝不误触。
- **单对话独立记忆**：每个对话的立绘选择、全身/特写模式、自动/手动模式、隐藏开关均按 `conversation_id` 独立存储——**同一个角色的不同对话/不同分卷可以各自固定不同立绘**，切换标签页互不串台。
- **代码与隐私数据完全隔离**：个人角色配置（`characters.json`）、立绘图片（`portraits/`）与单对话缓存全部存放在 Antigravity 持久化目录 **`PLUGIN_DATA`** 下，不进入插件代码仓库，更新代码不丢图、提交代码不泄密。
- **多种加角色 / 放图方式**：
  - 侧边栏顶部 **`+ 角色`** 弹窗直接创建角色（支持自定义别名、副标题、主题色与外挂本地立绘目录）；
  - **`+ 导入`** 按钮或直接**拖拽图片**（PNG / WebP / JPG / JFIF / GIF / AVIF）到侧边栏即可导入；
  - **`目录`** 按钮一键打开本机立绘文件夹批量放图；
  - **`rp-portrait-manager` Skill**：任意对话中用自然语言即可增删改角色或挂载外置立绘目录。

---

### 安装指南

**全程使用 Python 3 标准库，无需 `pip install` 任何第三方依赖。**

1. 克隆到 Antigravity 全局插件目录：
   - **Windows (PowerShell)**：
     ```powershell
     git clone https://github.com/mrda233/antigravity-roleplay-helper.git "$env:USERPROFILE\.gemini\config\plugins\antigravity-roleplay-helper"
     ```
   - **macOS / Linux**：
     ```bash
     git clone https://github.com/mrda233/antigravity-roleplay-helper.git ~/.gemini/config/plugins/antigravity-roleplay-helper
     ```
2. 插件会自动被 Antigravity 发现。在右侧边栏点 **`+`** → 选择 **「RP 立绘」** 即可打开立绘看板；新开空白对话即可自然语言触发换卷打包与角色库管理。

---

### 快速使用

#### 1. 换卷重开（建议新开空白对话触发以省额度）
- *"帮我把《对话标题》打包成下一卷启动包，输出到桌面"*
- *"给《对话标题》做第三卷启动包，世界书换用 `@世界书.txt`，角色设定用 `@角色卡.txt`"*
- *"帮我把 `@酒馆导出记录.txt` 做成反重力续写启动包，配上 `@世界书.txt` 和 `@角色卡.txt`"*

#### 2. 侧边栏立绘与角色库管理
- 点击右侧边栏 **`+`** → **「RP 立绘」** 打开面板，点 **`+ 角色`** 创建角色后直接拖入立绘即可；
- 或直接用自然语言说：
  - *"把新角色加进立绘角色库，别名 XXX，副标题 XXX"*
  - *"给某个角色挂载本地立绘目录 `D:\Portraits\...`"*
  - *"看看立绘角色库里现在有哪些角色"*

---

### 目录结构

```text
antigravity-roleplay-helper/
├── plugin.json                     # Antigravity 插件清单
├── mcp_config.json                 # 跨机便携 MCP Server 配置（零硬编码路径）
├── hooks.json                      # 0-Token 本地 RP 自动识别 Hook
├── characters.example.json         # 通用角色配置示例模板
├── templates/
│   └── startup_pack.xml.tmpl       # 6 层 XML 续写启动包模板
├── ui/
│   └── portrait_app.html           # 单文件自包含 MCP App 立绘前端
├── scripts/
│   ├── run_python.cmd              # Windows 通用 Python 3 启动器（跳过 WindowsApps 空壳）
│   ├── run_remake.ps1              # Remake Windows 免探测启动器
│   ├── remake_chat.py              # Remake CLI（--list / --search / --prepare / --assemble）
│   ├── adapters.py                 # Native + External 双模式读取层
│   ├── analyzer.py                 # 动态文风探测 + 压缩简报 + 末尾锚点筛选
│   ├── detector.py                 # 0-Token RP 识别 + 角色库 + 单对话偏好管理
│   ├── hook_pre_invocation.py      # PreInvocation Hook 入口
│   ├── mcp_server.py               # 纯 Python 标准库 SEP-1865 MCP App 服务
│   └── manage_characters.py        # 角色库管理 CLI
└── skills/
    ├── remake/SKILL.md             # 换卷重开 Skill
    └── portrait-manager/SKILL.md   # 自然语言角色库管理 Skill
```

---

### 开发避坑指南（Antigravity MCP App 侧边栏）

#### 坑点：重启 Antigravity 后，右侧 `aux_pane` 侧边栏标签页丢失并退回系统默认

- **典型现象**：
  - 导入多张内容较丰富的酒馆 V2 角色卡后，新建/派生对话中打开的「RP 立绘」侧边栏在重启 Antigravity 后消失，直接退回系统默认边栏；
  - 早期角色库还很小时打开过的老对话重启仍能留住，但只要在老对话里把该标签**关闭再重新打开**，下次重启后也会一起丢失；
  - 同环境下对比体积更小的 MCP App 侧边栏插件（入口返回约 13 KB），同样开关插件、重开标签并重启，侧边栏始终能够正常拉起。
- **代码级根因**：
  - Antigravity 宿主会将 `aux_pane` 入口工具的 `CallToolResult` 持久化到标签状态中用于重启恢复，且存在**体积阈值（实测超过 ~64 KB 即会丢弃/失效）**。
  - 早期实现将全库角色卡的完整 `description / worldbook / mes_example / greetings` 直接塞进了入口工具 `open_rp_portrait` 的 `structuredContent`：仅存少量轻量角色时返回约 **5 KB**（正常）；导入两张约 36~38 KB 的大型 V2 角色卡后，返回体直接飙升至 **79,846 字节（~80 KB）**，导致所有新写入该入口结果的侧边栏标签在重启时被宿主丢弃。
- **正确做法（开发铁律）**：
  1. **入口工具返回必须恒定轻量（建议 `< 1 KB`）**：`scripts/mcp_server.py` 中的 `tool_open_rp_portrait` 只返回最小就绪信号与会话摘要（`{"ready": true, "active_session": ...}`，实测仅 **465 字节**，无论后续存多少张大卡都不会膨胀）。
  2. **完整数据改由前端按需拉取**：`ui/portrait_app.html` 在 `ontoolresult` 收到 `ready` 信号（或初始化完成）后，立刻通过 `visibility: ["app"]` 的 `get_state` 工具拉取完整角色库，不占用宿主侧边栏标签的持久化配额。
  3. **统一使用 `${PLUGIN_ROOT}` 绝对占位符**：`mcp_config.json` 中显式写明 `${PLUGIN_ROOT}\scripts\run_python.cmd` 与 `${PLUGIN_ROOT}\scripts\mcp_server.py`，避免重启恢复时因工作目录差异导致拉起失败。
- **复测验证步骤**：
  1. 修改后先重启一次 Antigravity，使新版 `mcp_server.py` 与 `mcp_config.json` 生效；
  2. 在此前重启会掉标签的对话中重新打开「RP 立绘」（用 465 B 轻量结果刷新该标签状态）；
  3. 再次重启 Antigravity，确认侧边栏标签页稳定保留。

---

### 致谢、项目关系与授权条款

1. **[william00115511/antigravity-chat-exporter-skill](https://github.com/william00115511/antigravity-chat-exporter-skill)**（上游原版，MIT License）：提供 Antigravity 本地 SQLite（`.db`）、Protobuf `steps` 与 `transcript_full.jsonl` 日志解析思路。
2. **[mrda233/antigravity-chat-exporter-novel](https://github.com/mrda233/antigravity-chat-exporter-novel)**（姊妹项目，MIT License）：专注通用长对话归档与电子书 / 墨水屏阅读（MD / 小说 TXT / EPUB）。
3. **`antigravity-roleplay-helper`**（本项目，基于 `antigravity-chat-remake` 合并升级，MIT License）：整合低消耗换卷续写与 0-Token 侧边栏立绘看板，提供完整的反重力长篇角色扮演辅助体验。

采用 **MIT License** 开源授权，详见 [LICENSE](LICENSE)。

---

<br>

# English

## Antigravity Roleplay Helper

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.x-blue.svg)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen.svg)](#installation)

**`antigravity-roleplay-helper`** is an all-in-one native **Google Antigravity** plugin for long-form roleplay, unifying **low-token XML continuation startup packs (`roleplay-remake`)** and a **zero-token auto-detecting side-pane character portrait viewer (`RP 立绘`)** in a single toggleable bundle.

Zero Python third-party dependencies — 100% Python standard library.

### Highlights
- **Continuation Startup Packs (`roleplay-remake`)**: Compress 100k–170k+ token RP chats (native Antigravity `.jsonl`/`.db` or external SillyTavern/Markdown/TXT logs) into 5k–10k token 6-layer XML startup packs with automatic POV/style detection, milestone-tiered rolling memory, and meme/motif upsert deduplication.
- **Zero-Token Side-Pane Portrait Viewer (MCP App + Hook)**: Displays character portraits cleanly in the auxiliary side pane without touching the main chat DOM. Auto-detects RP chats (both `.jsonl` and legacy `.db`), stays hidden in normal dev chats, remembers portrait & display preferences **independently per conversation**, and supports drag-and-drop import, external directory mounting, and `+ 角色` GUI creation.
- **Strict Code / Personal Data Separation**: All personal character definitions (`characters.json`), portrait images (`portraits/`), and per-conversation caches live inside Antigravity's isolated `PLUGIN_DATA` directory — never inside the git repository.
- **Natural-Language Character Library Manager (`rp-portrait-manager`)**: Add, update, list, or mount external portrait folders via natural language in any conversation.

### Installation
```powershell
# Windows (PowerShell)
git clone https://github.com/mrda233/antigravity-roleplay-helper.git "$env:USERPROFILE\.gemini\config\plugins\antigravity-roleplay-helper"
```
```bash
# macOS / Linux
git clone https://github.com/mrda233/antigravity-roleplay-helper.git ~/.gemini/config/plugins/antigravity-roleplay-helper
```

### Developer Pitfalls (Antigravity MCP App Side Pane)

- **Side-pane tab disappearing after Antigravity restart**: Antigravity persists the `aux_pane` entrypoint tool's `CallToolResult` to restore side-pane tabs across restarts, subject to a payload size ceiling (observed to drop once the payload exceeds ~64 KB). Returning the entire V2 character library (descriptions, worldbooks, greetings, etc. — easily ~80 KB+ after importing a couple of large cards) from `open_rp_portrait` causes newly opened or reopened side-pane tabs to be discarded on restart.
  - **Fix / Rule**: Keep the entrypoint tool payload tiny (`< 1 KB`, e.g., `{"ready": true, "active_session": ...}` — **465 bytes** here), and hydrate the full character library immediately from the frontend via the app-only `get_state` tool (`visibility: ["app"]`). Also use `${PLUGIN_ROOT}` placeholders in `mcp_config.json` rather than relative script paths.

### Credits & License
Built upon [antigravity-chat-remake](https://github.com/mrda233/antigravity-chat-remake), complementary to [antigravity-chat-exporter-novel](https://github.com/mrda233/antigravity-chat-exporter-novel), and inspired by the native log/DB parsing foundation of [william00115511/antigravity-chat-exporter-skill](https://github.com/william00115511/antigravity-chat-exporter-skill). Released under the **MIT License** — see [LICENSE](LICENSE).

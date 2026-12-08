[简体中文](#简体中文) | [English](#english)

# 简体中文

## Antigravity Chat Remake Skill（角色扮演长对话重开 / 续卷启动包工具）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.x-blue.svg)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen.svg)](#安装指南)

**`antigravity-chat-remake`** 是一个专为长篇角色扮演（Roleplay）对话设计的原生 **Antigravity Agent Skill**。

当角色扮演聊到 35–100 轮、上下文飙升到 100k–170k tokens 导致额度消耗过快或缓存失效时，本工具能够将超长对话无损压缩为一份 **5k–10k tokens 的高保真 XML 续写启动包（`.txt`）**——在新开空白对话中直接粘入即可无缝接续剧情，**完整保住原对话的吐字欲望、人称视角、排版习惯、专属梗与核心里程碑记忆**。

> 与姊妹项目 [antigravity-chat-exporter-novel](https://github.com/mrda233/antigravity-chat-exporter-novel) 的定位区分：
> - `exporter-novel` 专注 **存档与电子书阅读**（MD / 小说 TXT / 墨水屏 EPUB）；
> - `chat-remake` 专注 **低消耗换卷重开与酒馆迁移**（纯 Python 标准库，零第三方依赖）。

---

### 核心功能

#### 双模式输入（原生直采 + 外部语料通吃）
- **模式一 · 反重力原生对话模式（Native）**：直接读取本地 Antigravity 会话底层日志（优先 `transcript_full.jsonl`，交叉比对 `.db` 数据库），**无需先手动导出完整聊天记录**。
  - **仅在首轮自动嗅探设定**：自动识别原对话首轮 `@` 引用或上传的世界书、角色卡、用户人设以及上一卷启动包 XML；自动忽略独立的 `对话示例` 类文件；
  - **显式覆盖优先**：若本轮手动传入了新版世界书或角色卡，优先级高于原对话旧设定；
  - **混沌首轮自动标出**：若原对话首轮把“旧开场白剧情”与“内嵌角色卡”混写在一起，自动标记交由模型剥离提纯。
- **模式二 · 外部语料导入模式（External）**：直接导入其他平台导出的 **`.txt` / `.md`** 聊天记录（支持 **SillyTavern 酒馆导出 `.txt`**、Antigravity 小说导出 `.txt`、Markdown 对话记录），完美适配跨软件“转生”续写。
  - **带空格角色名 & 宽容匹配**：通过行首高频 Top-2 聚类，精准切分如 `林 小雨: ...` / `Alice Smith: ...` 这类带空格的酒馆角色名，不会被正文里的冒号（如 `她低声说道：`）误切，且 `--char` / `--user` 参数自动忽略空格差异。

#### 低 Token 抽样与动态文风锁死
- **两段式省 Token 流水线**：本地脚本先将 10 万+字原文压缩为 1 万–2.4 万字的轻量简报（`brief.md`）喂给模型总结，**原文不进上下文**；总结完成后再由脚本无损拼接原版设定与末尾原文，零幻觉篡改。
- **动态文风自动探测**：剥离台词后自动判断叙述人称（第一人称 `我` vs 第三人称 `她/他`）、排版风格（全角括号 `（）` vs `*...*` vs 无符号白描段落）、字数/段数中位数与描写台词比，自动生成贴合原对话的 `<style_and_length_rules>`，绝不串味。
- **插图轮加长 & 中段高频梗提取**：检测到含图片的用户轮次时，自动放宽 AI 头部截取长度（约 420 字）以保留服饰/画面描写；同步提取每轮双引号、书名号与加粗关键词，防止漏掉中段自创梗。
- **清洁末尾锚点**：自动过滤末尾中断截断轮与连续重试轮，无损保留最后 N 轮完整对话作为 `<recent_dialogue>` 垫底，瞬间拉满新对话吐字惯性。

#### 无限滚动续写（默认开启，可按需关闭）
- **里程碑分层压缩（去流水账）**：第 3 卷起自动将更早的卷压缩为 **≤300–500 字/卷的核心里程碑**，近期卷保留 800–1200 字关键转折与伏笔，砍掉日常洗澡吃饭等流水账。
- **梗词典 Upsert 增量去重**：旧梗未变化则原样保留、重复梗自动合并、玩法演变则追加更新、彻底过时则清理。
- 支持通过命令行 `--rolling` / `--no-rolling` 或自然语言随时开关。

#### 零环境试错启动（Windows 专属优化）
- 内置 [scripts/run_remake.ps1](scripts/run_remake.ps1) 启动器，自动跳过微软商店的 `WindowsApps\python.exe` 空壳，50ms 内直连真实 Python 3 解释器并启用 `-X utf8`，避免 Agent 反复探测环境拖慢执行速度。

---

### 安装指南

**本项目全程使用 Python 3 标准库，无需 `pip install` 任何第三方依赖。**

#### 方式一：通过 Antigravity 自动安装（推荐）
直接复制以下提示词发给 Antigravity 助理，自动完成克隆与安装：
```text
请帮我从 https://github.com/mrda233/antigravity-chat-remake.git 克隆项目源码，安装到我的 Antigravity 全局技能目录（~/.gemini/config/skills/antigravity-chat-remake），并确认 SKILL.md 就绪可用。
```

#### 方式二：手动安装
1. 克隆仓库到 Antigravity 全局技能目录：
   - **Windows (PowerShell)**：
     ```powershell
     git clone https://github.com/mrda233/antigravity-chat-remake.git "$env:USERPROFILE\.gemini\config\skills\antigravity-chat-remake"
     ```
   - **macOS / Linux**：
     ```bash
     git clone https://github.com/mrda233/antigravity-chat-remake.git ~/.gemini/config/skills/antigravity-chat-remake
     ```
2. 重开一个新对话即可自动发现并触发 `antigravity-chat-remake` 技能。

---

### 使用方式（AI 助理自然语言触发 · 推荐）

> **省额度最佳实践**：永远**新开一个空白对话**来触发打包（不要在已经 100k+ 的原 RP 对话里喊打包）。

- **模式一（直接打包反重力里的某个对话）**：
  > *"帮我把《我的角色扮演对话-第二卷》打包成下一卷启动包，输出到桌面"*
  > *"给《XXX》做第三卷启动包，世界书换用 `@世界书.txt`，角色设定用 `@角色卡.txt`"*
  > *"给《XXX》做下一卷启动包，这次不要滚动合并以前几卷的记忆"*
- **模式二（从酒馆或外部 `.txt` / `.md` 聊天记录生成启动包）**：
  > *"帮我把 `@酒馆导出记录.txt` 做成反重力续写启动包，配上 `@世界书.txt` 和 `@角色卡.txt`"*

生成的成品默认保存在 `~/Desktop/Antigravity_Remakes/YYYY-MM-DD_<标题>_remake.txt`。开启下一卷新对话时，直接复制文件内容（或 `@` 引用）并在末尾接上你的下一句剧情动作即可无缝开聊。

---

### 使用方式（终端 CLI）

**Windows** 推荐使用内置免探测启动器 `scripts/run_remake.ps1`；**macOS / Linux** 直接使用 `python3 -X utf8 scripts/remake_chat.py`。

```powershell
# 1. 列出或检索本地 Antigravity 对话
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_remake.ps1 --list
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_remake.ps1 --search "对话标题关键词"

# 2. 模式一：从反重力原生对话生成预处理简报（支持 --id 或 --title）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_remake.ps1 --prepare --title "对话标题关键词" --worldbook "世界书.txt" --card "角色设定.txt"

# 3. 模式二：从外部酒馆 / 小说 .txt 或 .md 生成预处理简报
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_remake.ps1 --prepare --input "chat_export.txt" --worldbook "世界书.txt" --card "角色设定.txt"

# 4. 组装最终启动包 .txt（将模型生成的 summary.json 与原版设定、末尾原文无损焊合）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_remake.ps1 --assemble --manifest "<workdir>/manifest.json" --summary-json "<workdir>/summary.json" --volume "第二卷启动包"
```

#### CLI 参数速查

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `--list` | 关闭 | 列出本地所有 Antigravity 对话（UUID、更新时间、项目、标题） |
| `--search` | 无 | 按标题、项目名或 UUID 关键词检索本地对话 |
| `--prepare` | 关闭 | 第一阶段：解析对话、统计文风、提取压缩简报与末尾原文 |
| `--assemble` | 关闭 | 第二阶段：无损拼装最终 XML 启动包 `.txt` |
| `--id` / `--title` | 无 | 模式一：指定反重力对话 UUID 或标题关键词 |
| `--input` | 无 | 模式二：指定外部 `.txt` 或 `.md` 聊天记录文件路径 |
| `--worldbook` | 自动嗅探/继承 | 手动指定世界书路径（可重复传入多个文件） |
| `--card` | 自动嗅探/继承 | 手动指定角色卡路径 |
| `--user-persona` | 自动嗅探/继承 | 手动指定玩家/主角人设路径 |
| `--prev-pack` | 自动识别 | 手动指定上一卷启动包 `.txt` 用于增量滚动合并 |
| `--user` / `--char` | 自动识别 | 手动覆盖用户与角色名称（自动容忍空格差异） |
| `--rolling` / `--no-rolling` | **开启 (`True`)** | 控制是否继承并滚动合并前几卷记忆与梗词典 |
| `--recent-turns` | `2` | `<recent_dialogue>` 保留末尾清洁对话对数（偏短时自动补 1 对） |
| `--out` | `~/Desktop/Antigravity_Remakes` | 自定义成品输出目录 |
| `--volume` / `--filename` | `_remake` | 自定义文件名后缀或完整文件名 |
| `--overwrite` | 关闭 | 覆盖已有同名文件（默认自动追加 `_2`、`_3` 防覆盖） |

---

### 目录结构与 XML 6 层排布

```text
antigravity-chat-remake/
├── SKILL.md                     # Antigravity Skill 执行 SOP 与总结铁律
├── README.md                    # 中英双语说明文档
├── LICENSE                      # MIT 协议
├── templates/
│   └── startup_pack.xml.tmpl    # 6 层 XML 黄金排布骨架（防说明书腔 + 吃满前缀缓存）
└── scripts/
    ├── run_remake.ps1           # Windows 零探测快速启动器（自动避开 WindowsApps 空壳）
    ├── remake_chat.py           # 统一 CLI 入口（--list / --search / --prepare / --assemble）
    ├── adapters.py              # 双模式读取层（Native 反重力直采 + External .txt/.md）
    └── analyzer.py              # 动态文风/人称探测 + 压缩简报生成 + 末尾清洁锚点筛选
```

成品 `.txt` 采用 **上静下动、客观在前、文风贴底** 的 XML 隔离排布：
`<worldbook>` → `<user_persona>` → `<character_card>` → `<current_story_status>` → `<story_memory>` → `<style_and_length_rules>` → `<recent_dialogue>`。

---

### 致谢、项目关系与授权条款

本项目与以下两个项目构成清晰的上游演进与功能互补关系：

1. **[william00115511/antigravity-chat-exporter-skill](https://github.com/william00115511/antigravity-chat-exporter-skill)**（上游原版，MIT License）：提供 Antigravity 本地 SQLite 数据库（`.db`）、Protobuf `steps` 二进制结构与 `transcript_full.jsonl` 日志的底层解析与工作区映射框架，感谢原作者的开源贡献。
2. **[mrda233/antigravity-chat-exporter-novel](https://github.com/mrda233/antigravity-chat-exporter-novel)**（姊妹项目，MIT License）：基于上游原版二次开发，专注 **长篇对话归档与电子书 / 墨水屏阅读**（支持 Markdown、小说 TXT、墨水屏优化 EPUB、整轮分章、首句设定序章拆分与插图压缩）。
3. **[mrda233/antigravity-chat-remake](https://github.com/mrda233/antigravity-chat-remake)**（本项目，MIT License）：从上述项目的底层会话解析能力中剥离出零依赖的轻量读取层，专注 **角色扮演对话的低消耗换卷重开、里程碑分层滚动记忆、梗词典 Upsert 合并与跨平台（含 SillyTavern 酒馆）续写启动包生成**。

- 本项目继续采用 **MIT License** 开源授权，保留原始版权与授权声明，详见 [LICENSE](LICENSE)。

---

<br>

# English

## Antigravity Chat Remake Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.x-blue.svg)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen.svg)](#installation)

**`antigravity-chat-remake`** is a native **Antigravity Agent Skill** for compressing long, high-context roleplay chats (100k–170k+ tokens) into compact, high-fidelity **5k–10k token XML continuation startup packs (`.txt`)** — preserving prose style, verbosity, POV, inside jokes, and milestone memory without burning quota.

Zero external dependencies — 100% Python standard library.

### Key Features
- **Dual Input Modes**:
  - **Mode 1 (Native Antigravity)**: Reads local Antigravity logs directly (`transcript_full.jsonl` / `.db`) and sniffs Turn-1 `@`-referenced worldbooks, character cards, user personas, or previous remake packs (ignoring standalone example-dialogue files).
  - **Mode 2 (External Corpus)**: Parses exported `.txt` and `.md` logs — including **SillyTavern `.txt` exports** (supporting spaced names like `Alice Smith:` / `林 小雨:` with whitespace-tolerant matching), Antigravity novel exports, and Markdown chat logs.
- **Automatic Style & POV Detection**: Strips dialogue before detecting 1st-person vs 3rd-person narration, wrapper format (`（...）` vs `*...*` vs plain prose), median length, paragraph cadence, and dialogue ratio.
- **Image-Turn Awareness & Motif Extraction**: Widens AI head snippets (~420 chars) on image-bearing turns to keep visual/outfit details, and extracts quoted/bolded mid-paragraph motifs.
- **Infinite Rolling Memory (`--rolling` ON by default, `--no-rolling` to disable)**:
  - **Milestone-Tiered Compression**: Compresses older volumes to ≤300–500 chars of landmark milestones while stripping mundane filler.
  - **Meme/Motif Upsert Deduplication**: Retains unchanged recurring jokes, merges duplicates, and appends evolutions cleanly.
- **Zero-Probe Windows Launcher**: `scripts/run_remake.ps1` automatically bypasses the Microsoft Store `WindowsApps\python.exe` stub and invokes real Python 3 with `-X utf8` in `<50ms`.

### Installation
No `pip install` needed. Clone directly into your Antigravity global skills directory:

```bash
# macOS / Linux
git clone https://github.com/mrda233/antigravity-chat-remake.git ~/.gemini/config/skills/antigravity-chat-remake
```

```powershell
# Windows (PowerShell)
git clone https://github.com/mrda233/antigravity-chat-remake.git "$env:USERPROFILE\.gemini\config\skills\antigravity-chat-remake"
```

### Quick Usage
Open a **fresh blank Antigravity conversation** (to avoid paying the old chat's context cost) and ask naturally:
- *"Generate a next-volume startup pack for conversation `<title>`"*
- *"Build a remake startup pack from `@chat_export.txt`, `@worldbook.txt`, and `@card.txt`"*
- *"Pack the next volume for `<title>` without rolling older volume memories"*

Output files are saved to `~/Desktop/Antigravity_Remakes/` by default.

### Related Projects, Credits & License
This project sits in a clear lineage and complementary relationship with two related repositories:
1. **[william00115511/antigravity-chat-exporter-skill](https://github.com/william00115511/antigravity-chat-exporter-skill)** *(Upstream Original, MIT License)* — Created the foundational Antigravity local SQLite (`.db`), Protobuf `steps`, and `transcript_full.jsonl` extraction framework.
2. **[mrda233/antigravity-chat-exporter-novel](https://github.com/mrda233/antigravity-chat-exporter-novel)** *(Sister Project, MIT License)* — An enhanced fork of the upstream exporter tailored for **long-form archiving and e-book / e-ink reading** (MD / TXT / E-ink EPUB, turn-atomic chaptering, opening-prompt prologue splitting, and grayscale image bundling).
3. **[mrda233/antigravity-chat-remake](https://github.com/mrda233/antigravity-chat-remake)** *(This Project, MIT License)* — Distills the native local conversation reader into a zero-dependency stdlib adapter and focuses on **low-token roleplay continuation startup packs, milestone-tiered rolling memory, meme/motif upsert deduplication, and cross-platform (including SillyTavern) migration**.

Released under the **MIT License**, retaining upstream copyright and permission notices. See [LICENSE](LICENSE) for details.

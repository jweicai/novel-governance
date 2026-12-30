# novel-governance（小说编辑部协同写作与审稿制）

> **像写代码做 Code Review 一样写长篇小说**：严禁裸推 `main`，每一章都经过「助手备料 → 作者分支撰稿 + 去 AI 味硬 Linter → 责编独立 Review 返修闭环 → 助手同步台账 → PR + CI 全绿 → 合并 `main`」。

本插件参考 [`jweicai/task-governance`](https://github.com/jweicai/task-governance)（「主管–员工任务制协作」）架构，原生适配 Antigravity **`/swarm` 可见多 Agent 协作面板**，并结合 Git 分支、Pull Request、GitHub Actions CI 与零依赖 Python 校验锁，让 AI 团队像专业出版编辑部 + 研发团队一样协同连载长篇小说。

---

## 一、核心理念与团队分工

| 角色 | Skill 名称 | 对标研发角色 | 职责与写边界 |
| :--- | :--- | :--- | :--- |
| **人类总编（你）** | — | Tech Lead / Owner | 拍板故事方向、审批 **L3 高风险改动**（改总纲/卷纲/核心设定/回改旧章）、随时抽查 PR |
| **主编** | `chief-editor` | Coordinator / Release Manager | 读总控与看板 → 拆章卡与写边界 → `/swarm` 拉起可见班子 → 收精简 JSON 回执、督办返修 → 开 PR 与闸门把关（**不代写正文**） |
| **助手（资料员）** | `novel-assistant` | Tech Writer / DBA | **写前**：打包 `brief.md`（人物现态、待埋/待收伏笔、民俗禁忌、前章衔接），防作者遗忘；**写后**：对照定稿同步更新 `追踪/` 台账 |
| **作者（执笔）** | `novel-author` | Feature Developer | 在 `chapter/NNN-slug` 分支专心写/改 `正文/`，跑通 `lint_novel.py` 零报错，按责编 P0/P1 意见逐条返修（**严禁自审自批**） |
| **责编（审稿人）** | `novel-editor` | Independent Code Reviewer | 独立审查分支 diff 与全章，查去 AI 味、心理外化、人设口吻、细纲节奏与世界观穿帮，输出带行号 `review.md` 与 `PASS / REQUEST_CHANGES` |

### 合并 `main` 权限分级（L1 / L2 / L3）

- **L1（低风险）**：写前资料包、细纲初稿、单章错别字/标点微调 → 校验通过即可流转/合并。
- **L2（中风险 · 单章正文 + 追踪同步）**：必须走独立章节分支 + `lint_novel.py` 零 ERROR + 责编独立 `PASS`（`reviewer != author` 且 `p0_count == 0`）+ 助手同步 `追踪/` + 开 PR 且 CI 全绿。默认按 `project.json` 中的 `l2_merge_policy` 执行：
  - `"chief_editor"`：CI 全绿且责编 `PASS` 后，可由主编直接合并 PR 进 `main`；
  - `"human_only"`：必须等人类总编在 GitHub 点 Merge。
- **L3（高风险 · 改总纲/卷纲/核心设定/回改已合入旧章）**：必须附 `change-plan.md`（影响面 + 伏笔连锁评估 + 回退方案），**强制停在 PR 等待人类总编显式批准并合并**，任何 Agent 严禁代签。

---

## 二、安装插件

### macOS / Linux

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/jweicai/novel-governance.git ~/.gemini/config/plugins/novel-governance
```

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.gemini\config\plugins" | Out-Null
git clone https://github.com/jweicai/novel-governance.git "$env:USERPROFILE\.gemini\config\plugins\novel-governance"
```

### 后续更新

```bash
git -C ~/.gemini/config/plugins/novel-governance pull --ff-only
```

> 也可以在单个小说仓库中使用 `novel-bootstrap` 直接落地 `AGENTS.md`、`.agents/skills/`、`scripts/` 与 `.github/`，使未安装全局插件的环境同样开箱即用。

---

## 三、日常连载 5 步工作流

### 第 1 步：冷启动初始化（新书建库做一次）

在小说仓库打开主编会话，发送：

> 用 `novel-bootstrap` 初始化本书的小说编辑部流程，根据 `设定/文风与去AI味铁律.md` 配置文风硬 Linter，开启 GitHub PR 模板和 CI 校验，L2 单章由主编在责编 PASS + CI 全绿后合并，L3 改设定/大纲/旧章卡我人工合并。

初始化后生成 `00-创作总控.md`、`scripts/manage_novel_tasks.py`、`scripts/lint_novel.py`、`tasks/` 看板、`tasks/style-lint.json` 与 `.github/` PR 模板/CI。

### 第 2 步：用 `/swarm` 开新一章的编辑部班子

在输入框以 **`/swarm`** 开头下达指令，主编会在实时可见的 Swarm 面板拉起 **助手 / 作者 / 责编** 分工推进：

> `/swarm` 作为主编，请按 `novel-governance` 推进 `CH-002`（第002章）：
> 1. 先拉 `assistant` 按 `novel-assistant` 打包 `tasks/CH-002/brief.md`；
> 2. 切分支 `chapter/002-white-lanterns`，拉 `author` 按 `novel-author` 撰稿并跑通 `python3 scripts/lint_novel.py` 零报错；
> 3. 拉 `editor` 按 `novel-editor` 独立审稿，输出带行号 `tasks/CH-002/review.md` 与 `review_receipt.json`；若有 P0 问题直接 `@author` 返修直到 `PASS`；
> 4. `PASS` 后由 `assistant` 同步 `追踪/` 台账，跑通 `manage_novel_tasks.py --check`，推送分支并开 PR；CI 全绿后按 L2 规则合并 `main` 并刷新看板。

### 第 3 步：自动硬校验（本地 + GitHub Actions CI）

每次提交与开 PR 都会运行两把确定性硬锁（仅依赖 Python 3 标准库）：

```bash
# 1. 去 AI 味与追踪联动硬 Linter
python3 scripts/lint_novel.py --base origin/main

# 2. 七态状态机 + 写审分离 + 反口头完成锁
python3 scripts/manage_novel_tasks.py --check
```

### 第 4 步：审稿打回与返修闭环

责编发现任何 AI 味、心理未外化、人设 OOC、民俗穿帮或节奏拖沓时，在 `tasks/CH-NNN/review.md` 逐行标注 P0/P1，并在 Swarm 面板 `@chief-editor` 返回 `verdict: "REQUEST_CHANGES"`。主编直接 `@author` 按条返修，改完重新跑 Linter 并请 `@editor` 复审，直到 `p0_count == 0` 且 `verdict == "PASS"`。

### 第 5 步：PR 合并 `main` 与收工释放班子

- **L2 单章**：PR 上贴齐审稿摘要、字数、Linter 结果与追踪更新清单，待 GitHub Actions CI 全绿后由主编合并进 `main`（并更新 `task.json` 为 `已合入`、写回 `pr_url` 与 `merge_commit`）。
- **L3 设定/大纲/旧章改动**：开好 PR 并附 `change-plan.md`，停在 `待终审合并`，等待人类总编在 GitHub 审批合并。
- 本章收口后释放本轮 Swarm 成员，跨章/跨周状态全部沉淀在 `main` 分支与 `tasks/` 中。

---

## 四、目录结构

```text
novel-governance/
├── plugin.json                                 # Antigravity 插件清单
├── rules/AGENTS.md                             # 常驻红线：分支/PR铁律、写审分离、L1/L2/L3
└── skills/
    ├── novel-bootstrap/                        # 冷启动初始化骨架、CI 与 Linter
    │   ├── SKILL.md
    │   └── assets/
    │       ├── manage_novel_tasks.py           # 状态机 + DAG + 写审分离硬锁 + 看板渲染
    │       ├── lint_novel.py                   # 去 AI 味 + 禁标点 + 追踪联动 Linter
    │       ├── style-lint.json.tmpl            # 可自定义文风硬规则配置
    │       ├── project.json.tmpl               # 书目配置与 L2/L3 合并策略
    │       ├── scheduling.json.tmpl            # /swarm 角色与回执契约
    │       ├── 00-创作总控.md.tmpl             # ≤200 行当前态总控
    │       ├── brief-template.md               # 助手写前资料包模板
    │       ├── review-template.md              # 责编四维审稿报告模板
    │       ├── change-plan-template.md         # L3 大纲/设定/旧章变更评估模板
    │       ├── github/
    │       │   ├── PULL_REQUEST_TEMPLATE.md    # 章节/设定 PR 模板
    │       │   └── workflows/novel-ci.yml      # PR 自动 Linter + 状态机 CI
    │       ├── memory/                         # 岗位长期记忆模板（shared-taste + 四岗位各一份，≤150行防膨胀）
    │       └── example-chapter/                # 示范章节任务卡
    ├── chief-editor/                           # 主编（Coordinator）：排期、/swarm 调度、PR 闸门
    │   ├── SKILL.md
    │   └── references/
    │       ├── editorial-architecture.md       # 三层故事弧、情绪波形配比、防连载崩盘诊断
    │       └── editorial-leadership.md         # 高质量派单、识破假返修、分歧裁决与六项 PR 闸门
    ├── novel-assistant/                        # 助手（资料员）：写前 brief 打包、写后追踪同步
    │   ├── SKILL.md
    │   └── references/
    │       ├── continuity-and-bible.md         # 物理六账本、角色信息差矩阵、120 行 brief 压缩法
    │       └── foreshadowing-engineering.md    # 伏笔四态生命周期、三拍回收法则与 DAG 体检
    ├── novel-author/                           # 作者（执笔）：分支撰稿、Linter 自检、返修闭环
    │   ├── SKILL.md
    │   └── references/
    │       ├── scene-and-rhythm-craft.md       # MRU 因果铁律、Scene & Sequel、六大场景与七种钩子
    │       └── anti-ai-and-voice.md            # 深层 AI 结构病灶根治、心理外化库、五维声线分化
    └── novel-editor/                           # 责编（Reviewer）：独立四维审稿、P0/P1 批注、放行裁决
        ├── SKILL.md
        └── references/
            ├── editorial-review-craft.md       # 出版级三层审稿、Story Grid 五诫、隐性 AI 味扫雷
            └── review-rubric-and-feedback.md   # P0/P1 精确红线、高信号逐行批注四要素与复审防回归
```

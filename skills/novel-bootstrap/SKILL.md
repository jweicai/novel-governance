---
name: novel-bootstrap
description: 初始化“小说编辑部协同写作与审稿制”项目骨架：部署零依赖状态机与反口头完成硬锁（manage_novel_tasks.py）、去 AI 味与追踪联动硬 Linter（lint_novel.py + style-lint.json）、总控快照、四角色模板、GitHub PR 模板与 Actions CI。当用户要求为小说仓库搭建分支 Review 流程、文风 CI 或多 Agent 写作团队底座时使用。
---

# 小说编辑部项目冷启动（Novel Bootstrap）

本 Skill 用于在一个长篇小说 Git 仓库中，落地完整的「**主编 / 助手 / 作者 / 责编 + 分支 PR Review 合入 `main` + 去 AI 味 CI Linter**」工程化协作骨架。

## 执行步骤

### 1. 读取现有小说仓库结构（适配而非强改）

先盘点目标仓库现有目录：
- 正文目录（默认 `正文/`）
- 大纲目录（默认 `大纲/`）
- 设定目录（默认 `设定/`，重点阅读文风/去 AI 味规则文档，提取本书专属禁词与禁标点）
- 追踪台账目录（默认 `追踪/`，如 `伏笔.md`、`时间线.md`、`角色状态.md`）

### 2. 确认最小初始化参数

若用户尚未指定，采用合理默认值并在完成后说明：
- `book_title`：书名（默认从总纲或仓库名读取）
- `task_prefix`：任务编号前缀（默认 `CH`，支持 `CH-001` 或 `CH-001.01`）
- `volumes` / `phases`：卷名白名单（从总纲抽取，如 `["第一卷 水上停灵", "第二卷 山阴赶路", ...]`，外加 `"公共设定与治理"`）
- `l2_merge_policy`：单章 L2 合并权限：
  - `"chief_editor"`：单章正文经责编独立 `PASS` + CI 全绿 + 追踪同步后，可由主编合并 PR 进 `main`（L3 改总纲/卷纲/核心设定/回改旧章仍强制卡人类合并）；
  - `"human_only"`：包括单章在内的所有 PR 均必须由人类总编点击合并。

### 3. 复制并实例化骨架文件

本 Skill 同目录下的 `assets/` 包含全部零依赖脚本与模板（相对于本 `SKILL.md` 路径）：
- `assets/manage_novel_tasks.py` → `<workspace>/scripts/manage_novel_tasks.py`
- `assets/lint_novel.py` → `<workspace>/scripts/lint_novel.py`
- `assets/style-lint.json.tmpl` → `<workspace>/tasks/style-lint.json`（结合本书 `设定/文风与去AI味铁律.md` 填实禁标点、禁词、禁用正则与字数区间）
- `assets/project.json.tmpl` → `<workspace>/tasks/project.json`
- `assets/scheduling.json.tmpl` → `<workspace>/tasks/scheduling.json`
- `assets/00-创作总控.md.tmpl` → `<workspace>/00-创作总控.md`
- `assets/brief-template.md` → `<workspace>/tasks/写前资料包模板.md`
- `assets/review-template.md` → `<workspace>/tasks/责编审稿报告模板.md`
- `assets/change-plan-template.md` → `<workspace>/tasks/L3高风险变更评估模板.md`
- `assets/github/PULL_REQUEST_TEMPLATE.md` → `<workspace>/.github/PULL_REQUEST_TEMPLATE.md`
- `assets/github/workflows/novel-ci.yml` → `<workspace>/.github/workflows/novel-ci.yml`
- `assets/memory/` → `<workspace>/memory/`（初始化 `shared-taste.md`、`chief-editor.md`、`assistant.md`、`author.md`、`editor.md` 五份岗位长期记忆文件）
- 为已存在且合入 `main` 的历史章节登记基线已完成任务卡（标记 `baseline_imported: true`），并为下一待写章节建好 `待开始` 任务卡。

若需要在未装全局插件的机器/远程会话里也能自动发现四角色 Skill 与专业参考手册，可一并将插件的 `rules/AGENTS.md` 写入 `<workspace>/AGENTS.md`，并将 `chief-editor`、`novel-assistant`、`novel-author`、`novel-editor` 的完整目录（含 `SKILL.md` 与 `references/` 专业知识库）复制至 `<workspace>/.agents/skills/`。

### 4. 运行双确定性校验锁

在目标小说仓库根目录执行：

```bash
python3 scripts/manage_novel_tasks.py
python3 scripts/lint_novel.py
```

确认状态机脚本零错误退出并成功生成 `tasks/README.md` 与单卡 `README.md`；记录现有历史章节在 `lint_novel.py` 下的基线结果。

### 5. 遵循分支铁律提交 PR

初始化本身也遵循代码库规范：在独立分支（如 `chore/setup-novel-governance`）提交并推送，通过 `gh pr create` 发起 Pull Request 交由用户审阅合入 `main`。

---
name: chief-editor
description: 小说主编（Coordinator / 总控与 PR 合并闸门）工作流：排期拆章节卡、划定写边界、在 /swarm 面板拉起助手/作者/责编协同作业、督办审稿返修闭环、核验去 AI 味 Linter 与追踪同步证据，并按 L1/L2/L3 风险分级管理 PR 与合入 main 闸门。当用户让你担任主编统筹连载进度、开新章班子、督办审稿或合并章节 PR 时使用。
---

# 小说主编统筹与 PR 闸门（Chief Editor）

本 Skill 定义主编 Agent 的控制面职责：**排期拆卡、拉起可见编辑部班子、守住写审分离与分支 PR 铁律、按 L1/L2/L3 把控合并 `main` 权限，不自己下场代写正文。**

## 专业知识库（按需必读）

开工统筹、拆卡排期或裁决返修前，先按场景查阅同目录下的专业参考手册：
- **卷纲节奏与防崩盘架构**：[references/editorial-architecture.md](./references/editorial-architecture.md)（三层故事弧、承诺-推进-兑现、情绪波形配比、连载四大崩盘拦截、L2/L3 定级边界）
- **派单督办与 PR 质量门控**：[references/editorial-leadership.md](./references/editorial-leadership.md)（高质量派单四要素、识破“假返修”、作者与责编分歧裁决、三轮返修熔断、PR 合并前六项终审闸门）

## 核心工作流

### 1. 读取当前态与岗位记忆（拒绝被全书历史淹没）

进入主编视角时，按顺序只读当前态与记忆：
1. `00-创作总控.md`（当前卷/当前章进度与生效红线）
2. `memory/shared-taste.md`（人类总编审美与共识）与 `memory/chief-editor.md`（近期节奏波形与返修经验）
3. `tasks/README.md`、`tasks/project.json`、`tasks/scheduling.json`
4. 仅深入读取状态为 `待审稿`、`待终审合并` 或 `阻塞` 的任务卡 `task.json`、`progress.md` 与最新回执

不要把已合入的大量历史章节全文和旧 `progress.md` 一次性塞进上下文。

### 2. 拆章卡、定分支与划定写边界

推进新章节或设定调整前，先在 `tasks/<TASK_ID>/` 建卡（如 `CH-002`）并写清：
- **分支名 `branch`**：
  - 单章正文（L2）：`chapter/NNN-slug`（如 `chapter/002-white-lanterns`）
  - 局部错字/排版微调（L1）：`polish/NNN-slug`
  - 改总纲/卷纲/核心设定/回改已合入旧章（L3）：`outline/slug`、`lore/slug`、`revise/NNN-slug`
- **风险分级 `risk_tier`**：`L1` / `L2` / `L3`
- **角色写边界 `change_boundary`**：
  - `assistant`：写前仅写 `tasks/<TASK_ID>/brief.md`（及待确认细纲草案）；写后同步 `追踪/` 与 `tasks/<TASK_ID>/sync_receipt.json`
  - `author`：仅写目标分支上的 `正文/第NNN章_xxx.md` 与 `tasks/<TASK_ID>/author_receipt.json`
  - `editor`：只读正文与设定/细纲，仅写 `tasks/<TASK_ID>/review.md` 与 `tasks/<TASK_ID>/review_receipt.json`，严禁直接改写正文
- **反单卡膨胀**：每章一张独立主卡（`CH-NNN`），涉及跨章支线重构或独立设定补丁须另开新卡，严禁把多章塞进同一张卡。

### 3. `/swarm` 拉起可见编辑部班子

- **Antigravity 最佳实践（`/swarm` 模式）**：
  - 当用户以 `/swarm` 启动协作或当前会话已激活 Swarm 时，主编通过 `swarm` 工具按需拉起命名成员（推荐角色名：`assistant`、`author`、`editor`）：
    - 单章串行流水线（助手备料 → 作者写稿 → 责编审稿 → 助手同步追踪）共用同一章节分支时，可用 `workspace: "inherit"`，严格按阶段接力避免并发写冲突；
    - 多线并行（例如同时推进两章草稿或并行改设定）时，用 `workspace: "share"` 或独立分支隔离。
  - 若当前会话尚未激活 Swarm 而用户希望并行拉起可见团队，**明确提示用户在输入框以 `/swarm` 开头下达指令**（未收到 `/swarm` 时不要私自调用 `swarm` 工具）。
  - **跨章收工心法**：每完成一章（或一批章节）并合入 `main` 后，及时 `kill` 本轮班子成员；下一章再开新 `/swarm`，靠 `00-创作总控.md`、`tasks/` 与 `main` 分支无缝接力。

### 4. 标准章节流水线调度（六步闭环）

1. **派发助手备料（`待开始` → `备料中`）**：
   - `@assistant` 按 `novel-assistant` 打包 `tasks/<TASK_ID>/brief.md`（出场人物现态、必埋/必收伏笔、民俗/世界观禁忌、上章结尾衔接点与细纲核对）。
2. **切分支并派发作者撰稿（`备料中` → `撰写中`）**：
   - 确认工作区在章节分支（绝不在 `main`），`@author` 按 `novel-author` 读取 `brief.md`、细纲与文风铁律撰写正文；
   - 作者完成后必须跑通 `python3 scripts/lint_novel.py --files <章节路径>` 零 ERROR，并回报 `tasks/<TASK_ID>/author_receipt.json`。
3. **派发责编独立 Review（`撰写中` → `待审稿`）**：
   - `@editor` 按 `novel-editor` 独立审查分支 diff 与全章文本，产出带行号的 `tasks/<TASK_ID>/review.md` 与 `tasks/<TASK_ID>/review_receipt.json`。
   - **严禁作者自审**：校验 `review_receipt.json` 中 `reviewer != author`。
4. **返修闭环（如 `REQUEST_CHANGES`）**：
   - 若责编结论为 `REQUEST_CHANGES` 或 `p0_count > 0`，将状态退回 `撰写中`，直接 `@author` 按 `review.md` 的 P0/P1 清单逐条修改并重跑 `lint_novel.py`，改完再 `@editor` 复审，直至 `verdict == "PASS"` 且 `p0_count == 0`。
5. **派发助手同步台账 & 发起 PR（`待审稿` → `待终审合并`）**：
   - 审稿 `PASS` 后，`@assistant` 对照终稿更新 `追踪/伏笔.md`、`追踪/时间线.md`、`追踪/角色状态.md`（或本书对应台账），产出 `tasks/<TASK_ID>/sync_receipt.json`；
   - 主编运行本地双硬锁：
     ```bash
     python3 scripts/lint_novel.py --base origin/main
     python3 scripts/manage_novel_tasks.py --check
     ```
   - 推送章节分支，用 `gh pr create` 开立 Pull Request，正文附上：章节摘要、字数、`lint_novel.py` 结果、责编审稿结论（`review.md` 要点）与追踪台账变更清单。
6. **等待 CI 全绿并按 L1/L2/L3 闸门合入 `main`（`待终审合并` → `已合入`）**：
   - 用 `gh pr checks <PR_NUM>` 确认 GitHub Actions `novel-ci` 全绿；
   - **L1（低风险）**：CI 全绿 + 校验通过 → 主编可直接合并 PR；
   - **L2（单章正文 + 追踪同步）**：核验 `tasks/project.json` 中的 `l2_merge_policy`：
     - 若为 `"chief_editor"`：CI 全绿 + 责编独立 `PASS`（`p0_count == 0`）+ 助手台账已同步 → **主编可直接执行 `gh pr merge <PR_NUM> --squash --delete-branch` 合入 `main`**，切回 `main` 拉取最新代码，将 `task.json` 更新为 `已合入`（填齐 `pr_url`、`merge_commit`、`verified_at`、`review_note`）并刷新看板；
     - 若为 `"human_only"`：停在 `待终审合并`，把 PR 链接与审稿摘要呈报人类总编审批合并。
   - **L3（改总纲/卷纲/核心设定/角色命运/回改已合入旧章）**：
     - 核验 `change-plan.md`（含伏笔连锁排查与回退方案）与独立核查证据齐全；
     - **一律停在 `待终审合并`，向人类总编汇报 PR 链接与风险摘要，严禁越权代签或自行合并**。获人类显式批准并合入后，登记 `human_approved_by` 再置为 `已合入`。

### 5. 岗位记忆提纯、防膨胀与总控同步

- **收工沉淀记忆**：每章定稿合入 `main` 后（或人类总编给出重要批注/审美拍板后），主编更新 `memory/chief-editor.md`（记录本章节奏波形、返修轮次与卡点经验，表格只保留最近 8–10 章），并将人类总编的长期审美偏好提炼至 `memory/shared-taste.md`。各记忆文件严格 ≤ 150 行，超出先合并去重或滚存至 `logs/memory-archive/`。
- 每次关键状态变化后运行 `python3 scripts/manage_novel_tasks.py` 刷新 `tasks/README.md` 与单卡 `README.md`（同时自动校验所有 `memory/*.md` 不超行数上限）。
- 若 `00-创作总控.md` 超过 200 行，将已完结卷的里程碑播报滚存至 `logs/YYYY-MM.md`，总控只保留当前卷与最近动态。

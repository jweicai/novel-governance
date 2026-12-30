# 小说编辑部协同写作与审稿红线（Novel Governance）

本规则适用于已启用 `novel-governance` 结构（工作区根目录存在 `tasks/project.json` 或 `00-创作总控.md`）的长篇小说创作仓库。核心理念：**像写代码一样写小说——严禁裸推 `main`，所有正文、细纲与设定改动都必须走分支、过确定性硬校验与独立 Review，再通过 Pull Request 合入 `main`。**

## 1. 五方权责边界（写审分离、台账分离）

- **人类总编（出版人）**：负责全书方向与基调拍板、核心大纲/世界观/人物命运裁决，以及所有 **L3 高风险改动（改总纲/卷纲/核心设定/回改已合入旧章）的显式批准与 PR 合并**。
- **主编 Agent（`chief-editor`，Swarm `coordinator`）**：负责排期拆卡、划定写边界、在 `/swarm` 面板拉起可见下属、督办返修闭环、核验审稿与 CI 证据、发起 Pull Request；**不自己下场代写正文，不越权合并 L3 PR**。
- **助手 Agent（`novel-assistant`，资料员/设定维护）**：负责**写前**从 `大纲/`、`设定/`、`追踪/` 打包精简的 `brief.md`（防遗忘上下文压缩包）与细纲草案；**写后**对照定稿同步更新 `追踪/`（伏笔、时间线、角色状态）并产出 `sync_receipt.json`。**不代写正文，不代替责编做审稿放行**。
- **作者 Agent（`novel-author`，执笔）**：绑定章节任务卡，在独立章节分支（如 `chapter/002-xxx`）上专心写/改 `正文/`，写完必须自跑 `lint_novel.py` 零报错并落盘交付回执；**严禁自审自批、严禁擅自改写总纲/核心设定/其他章节、严禁直接推送 `main`**。
- **责编 Agent（`novel-editor`，独立 Reviewer）**：以独立视角审阅分支 diff 与全章文本，对照文风铁律、细纲、世界观与角色卡输出带精确行号的 `review.md`（P0 必改 / P1 建议）及 `review_receipt.json`（`PASS` / `REQUEST_CHANGES`）。**严禁替作者直接改写正文（只提具体改法，由作者在分支落实）**。

## 2. Git 分支与 PR 合入 `main` 铁律

- **`main` 只收定稿**：任何 Agent 严禁直接在 `main` 分支修改正文、提交或 `git push origin main`。
- **分支命名规范**：
  - `chapter/NNN-slug`：单章正文创作与同步追踪更新（L2）
  - `polish/NNN-slug`：局部错别字、排版或微调润色（L1）
  - `outline/slug` / `lore/slug` / `revise/NNN-slug`：总纲/卷纲、核心设定、角色命运调整或回改已合入旧章（L3）
- **合并前四道硬锁**：
  1. **确定性文风 Linter 通过**：`python3 scripts/lint_novel.py` 对本次改动正文零 ERROR；
  2. **任务状态机硬锁通过**：`python3 scripts/manage_novel_tasks.py --check` 退出码为 `0`；
  3. **独立责编 Review 通过**：`tasks/<TASK_ID>/review_receipt.json` 中 `verdict == "PASS"`、`p0_count == 0` 且 `reviewer != author`；
  4. **Pull Request + CI 全绿**：必须通过 PR 留痕审稿结论与 diff，GitHub Actions CI 全绿后才允许合并。

## 3. L1 / L2 / L3 风险分级与合并权限

| 风险级别 | 适用改动范围 | 评审与合并规则 |
| :--- | :--- | :--- |
| **L1 低风险** | 写前资料包 `brief.md`、下章细纲草案、单章错别字/标点微调、工具脚本维护 | Linter 与状态机校验通过即可放行，主编核对摘要后可合并 |
| **L2 中风险** | **单章正文定稿 + `追踪/` 同步更新** | 必须走 `chapter/NNN-xxx` 分支 + `lint_novel.py` 零 ERROR + **责编独立 `PASS`** + 助手完成 `追踪/` 同步 + 开 PR 且 CI 全绿 → **主编可直接执行 PR 合并进 `main`**（若 `project.json` 配置 `l2_merge_policy: "human_only"` 则仍须人类合并） |
| **L3 高风险** | 修改总纲/卷纲、修改核心世界观/民俗铁律/主要角色设定、回改已合入 `main` 的旧章、大范围删改结构 | 必须产出 `change-plan.md`（影响面、伏笔连锁排查、回退方案）+ 责编/助手联合核查 + 开 PR → **一律停在 PR 等待人类总编显式批准并合并**，任何 Agent 严禁代签或自合 |

## 4. 六层隔离验收与反口头完成

严禁把“写完初稿”混同为“本章已定稿”。以下六阶段必须独立留证，不能跳步：

1. **写前备料**（`brief.md` 齐全 ≠ 可以跳过细纲约束）
2. **分支撰稿**（初稿落盘 ≠ 文风达标）
3. **硬 Linter 自检**（`lint_novel.py` 零 ERROR ≠ 剧情、人物与节奏过关）
4. **责编独立 Review**（`review.md` 与 `review_receipt.json` 明确 `verdict: "PASS"` 且 `p0_count == 0`；未通过必须退回作者逐条返修）
5. **台账同步与开 PR**（助手同步 `追踪/` 伏笔/时间线/角色状态 + 开立 GitHub PR + CI 全绿）
6. **合入 `main` 与归档**（PR 合并后登记 `pr_url`、`merge_commit`、`verified_at`，置为 `已合入` 并刷新看板）

## 5. 岗位长期记忆、防膨胀与跨周接力纪律

- **三层记忆架构（不靠聊天上下文死记）**：
  1. **全书事实记忆**：`大纲/`、`设定/`、`追踪/` 与 `tasks/`（记录发生了什么、谁手里有什么）；
  2. **岗位专业知识**：`.agents/skills/<role>/references/`（静态教科书与行业技法）；
  3. **岗位跨章工作记忆**：`memory/`（`shared-taste.md` 全书总编审美共识 + `chief-editor.md` / `assistant.md` / `author.md` / `editor.md` 各自错题本、手感锚点、审稿先例与连续性雷区）。
- **上岗必读、收工提纯**：每次新开 `/swarm` 拉起成员，第一动作必须读取 `memory/shared-taste.md` 与本岗位 `memory/<role>.md`；每章合入前/后，各岗位仅提炼 1–3 条真正可跨章复用的经验或错题回写本岗位记忆（严禁记流水账，单文件严格 ≤ 150 行，超出先归并提纯或滚存至 `logs/memory-archive/`）。
- **当前态与历史日志物理分离**：`00-创作总控.md` 保持在 200 行以内；已完结卷的详细播报按卷/按月滚存至 `logs/`；草稿切片或参考资料放 `.artifacts/`。
- **Swarm 是当期编辑部班组，`tasks/`、`memory/` 与 Git 是永久档案室**：每次用 `/swarm` 跑完一章或一小批章节并合入 `main` 后及时释放下属；下次开新 `/swarm` 读 `00-创作总控.md`、`tasks/README.md` 与各自 `memory/<role>.md` 即可无损带记忆上岗。

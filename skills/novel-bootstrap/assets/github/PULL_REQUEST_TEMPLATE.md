## 改动类型与风险级别

- 关联任务卡：`CH-NNN`
- 风险级别：
  - [ ] **L1 低风险**（写前资料包 / 细纲草案 / 局部错字排版微调 / 工具脚本）
  - [ ] **L2 中风险**（单章正文定稿 + `追踪/` 同步 — 责编 PASS + CI 全绿后可按策略由主编合并）
  - [ ] **L3 高风险**（修改总纲/卷纲/核心设定/角色命运/回改已合入旧章 — **必须等待人类总编审批合并**）

## 本次变更摘要

- 新增/修改正文：
- 字数统计：约 `____` 字
- 核心情节 / 改动要点：

## 团队交付与独立审稿证据

- [ ] **助手备料**：`tasks/CH-NNN/brief.md` 已核对细纲与前章衔接
- [ ] **作者硬自检**：`python3 scripts/lint_novel.py --base origin/main` → `ERROR 0`
- [ ] **责编独立 Review（写审分离）**：`tasks/CH-NNN/review.md` 与 `review_receipt.json` 裁决为 `PASS`（`p0_count == 0`，`reviewer != author`）
- [ ] **助手台账同步**：已按终稿同步更新 `追踪/伏笔.md`、`追踪/时间线.md`、`追踪/角色状态.md`
- [ ] **状态机校验锁**：`python3 scripts/manage_novel_tasks.py --check` 通过
- [ ] *(仅 L3 必填)* 已附 `tasks/CH-NNN/change-plan.md` 并等待人类总编显式审批

## 责编审稿结论摘录

> 粘贴 `review_receipt.json` 的 `summary` 与本轮已闭环的 P0/P1 摘要：

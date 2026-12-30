#!/usr/bin/env python3
"""小说编辑部协同写作任务状态机校验锁与看板渲染器（仅依赖 Python 3 标准库）。

核心职责：
1. 校验 tasks/<PREFIX>-*/task.json 的字段完整性、状态白名单、卷/阶段白名单与 DAG 无环性；
2. 强执行“写审分离”与“反口头完成”硬锁：
   - 待审稿：正文文件须真实存在且登记 author；
   - 待终审合并 / 已合入（L2/L3 非基线导入卡）：必须具备 review_receipt.json，且 verdict == "PASS"、p0_count == 0、reviewer != author；
   - L3 高风险卡合入前必须具备 change-plan.md 与 human_approved_by；
   - 已合入必须具备真实存在的 evidence、verified_at、review_note、pr_url 或 merge_commit，且前置依赖全部已合入；
3. 自动渲染只读全局看板 tasks/README.md 与单任务卡片 tasks/<ID>/README.md。
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / 'tasks'
PROJECT_CONFIG_PATH = TASKS_DIR / 'project.json'

STATES = [
    '待开始',
    '备料中',
    '撰写中',
    '待审稿',
    '待终审合并',
    '阻塞',
    '已合入',
    '暂缓',
]
RISK_TIERS = ['L1', 'L2', 'L3']
L2_MERGE_POLICIES = ['chief_editor', 'human_only']

DEFAULT_CONFIG = {
    'book_title': ROOT.name,
    'task_prefix': 'CH',
    'goal': '推进长篇小说连载：所有章节与设定变更均走分支、Linter 与独立责编 Review 后通过 PR 合入 main。',
    'l2_merge_policy': 'chief_editor',
    'phases': [
        '公共设定与治理',
        '第一卷',
    ],
    'deprecated_terms': [],
    'max_task_json_bytes': 16384,
    'max_progress_bytes': 25600,
    'max_overview_lines': 200,
    'max_memory_lines': 150,
}


def load_project_config():
    config = dict(DEFAULT_CONFIG)
    if PROJECT_CONFIG_PATH.exists():
        user_cfg = json.loads(PROJECT_CONFIG_PATH.read_text(encoding='utf-8'))
        config.update(user_cfg)
    prefix = config['task_prefix']
    if not re.fullmatch(r'[A-Z][A-Z0-9]{1,9}', prefix):
        raise ValueError(f'tasks/project.json: 无效的 task_prefix: {prefix}')
    if config.get('l2_merge_policy') not in L2_MERGE_POLICIES:
        raise ValueError(
            f'tasks/project.json: 无效的 l2_merge_policy: {config.get("l2_merge_policy")}，允许值：{L2_MERGE_POLICIES}'
        )
    return config


def read_tasks(config):
    prefix = config['task_prefix']
    id_pattern = re.compile(rf'{re.escape(prefix)}-\d{{3}}(?:\.\d{{2}})?')
    tasks = []
    for task_file in sorted(TASKS_DIR.glob(f'{prefix}-*/task.json')):
        raw_text = task_file.read_text(encoding='utf-8')
        task = json.loads(raw_text)
        tid = task.get('id')
        if tid != task_file.parent.name:
            raise AssertionError(f'{task_file}: id ({tid}) 与目录名 ({task_file.parent.name}) 不一致')
        if not id_pattern.fullmatch(tid):
            raise AssertionError(f'{task_file}: 无效任务 ID {tid}（期望 {prefix}-NNN 或 {prefix}-NNN.MM）')
        if task.get('status') not in STATES:
            raise AssertionError(f'{task_file}: 无效状态 {task.get("status")}，允许值：{STATES}')
        if task.get('risk_tier', 'L2') not in RISK_TIERS:
            raise AssertionError(f'{task_file}: 无效风险级别 {task.get("risk_tier")}，允许值：{RISK_TIERS}')
        task['_raw_bytes'] = len(raw_text.encode('utf-8'))
        task['_raw_text'] = raw_text
        tasks.append(task)
    return tasks


def _check_review_receipt(tid, task):
    receipt_path = TASKS_DIR / tid / 'review_receipt.json'
    if not receipt_path.exists():
        raise AssertionError(f'{tid}: 缺少责编独立审稿回执 {receipt_path.relative_to(ROOT)}')
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    verdict = receipt.get('verdict')
    p0_count = receipt.get('p0_count')
    reviewer = (receipt.get('reviewer') or '').strip()
    author = (receipt.get('author_reviewed') or task.get('author') or '').strip()

    if verdict != 'PASS':
        raise AssertionError(f'{tid}: review_receipt.json verdict 为 "{verdict}"，未达 PASS 不允许进入终审或合入')
    if not isinstance(p0_count, int) or p0_count != 0:
        raise AssertionError(f'{tid}: review_receipt.json p0_count 为 {p0_count}，存在未清零 P0 阻断项')
    if not reviewer:
        raise AssertionError(f'{tid}: review_receipt.json 缺少独立审稿人 reviewer 字段')
    if author and reviewer == author:
        raise AssertionError(f'{tid}: 违反写审分离铁律！reviewer ({reviewer}) 不能与 author ({author}) 相同')

    report = receipt.get('review_report') or f'tasks/{tid}/review.md'
    if not (ROOT / report).exists():
        raise AssertionError(f'{tid}: 审稿报告文件不存在 {report}')


def validate(tasks, config):
    warnings = []
    by_id = {t['id']: t for t in tasks}
    if len(by_id) != len(tasks):
        raise AssertionError('存在重复任务 ID')

    allowed_phases = set(config.get('phases') or [])
    deprecated_terms = config.get('deprecated_terms') or []
    max_task_bytes = config.get('max_task_json_bytes', 16384)
    max_progress_bytes = config.get('max_progress_bytes', 25600)

    for task in tasks:
        tid = task['id']
        status = task['status']
        risk_tier = task.get('risk_tier', 'L2')
        baseline = bool(task.get('baseline_imported', False))

        for dep in task.get('dependencies', []):
            if dep not in by_id:
                raise AssertionError(f'{tid}: 依赖不存在 {dep}')
        if task.get('parent_id') and task['parent_id'] not in by_id:
            raise AssertionError(f'{tid}: 父任务不存在 {task["parent_id"]}')
        if allowed_phases and task.get('phase') not in allowed_phases:
            raise AssertionError(
                f'{tid}: 卷/阶段 "{task.get("phase")}" 不在 project.json 白名单中：{sorted(allowed_phases)}'
            )
        if status in ('备料中', '撰写中', '待审稿') and not task.get('owner'):
            raise AssertionError(f'{tid}: 当前状态 "{status}" 缺少当前负责人 owner')
        if status == '阻塞' and not task.get('blocker'):
            raise AssertionError(f'{tid}: 阻塞任务缺少具体阻断原因 blocker')

        for field in ('title', 'phase', 'scope', 'acceptance', 'artifacts', 'next_action', 'change_boundary'):
            if not task.get(field):
                raise AssertionError(f'{tid}: 缺少必填字段 {field}')

        for evidence in task.get('evidence', []):
            if not (ROOT / evidence).exists():
                raise AssertionError(f'{tid}: 证据文件不存在 {evidence}')

        chapter_file = task.get('chapter_file')
        if status in ('待审稿', '待终审合并', '已合入') and chapter_file:
            if not (ROOT / chapter_file).exists():
                raise AssertionError(f'{tid}: 状态为 "{status}"，但正文文件不存在 {chapter_file}')

        # 独立审稿硬锁：非基线导入的 L2/L3 任务进入待终审合并或已合入前必须具备 PASS 审稿回执
        if not baseline and risk_tier in ('L2', 'L3') and status in ('待终审合并', '已合入'):
            _check_review_receipt(tid, task)

        # L3 高风险硬锁：必须具备 change-plan.md；已合入必须具备人类授权人
        if not baseline and risk_tier == 'L3' and status in ('待终审合并', '已合入'):
            cp_path = TASKS_DIR / tid / 'change-plan.md'
            if not cp_path.exists():
                raise AssertionError(f'{tid}: L3 高风险任务缺少变更影响评估 {cp_path.relative_to(ROOT)}')
        if not baseline and risk_tier == 'L3' and status == '已合入':
            if not (task.get('human_approved_by') or '').strip():
                raise AssertionError(f'{tid}: L3 高风险任务置为已合入必须登记 human_approved_by（人类总编显式授权）')

        if status == '已合入':
            if not (task.get('evidence') and task.get('verified_at') and task.get('review_note')):
                raise AssertionError(f'{tid}: 状态为已合入，但缺少 evidence / verified_at / review_note')
            if not baseline and not (task.get('pr_url') or task.get('merge_commit')):
                raise AssertionError(f'{tid}: 非基线任务置为已合入，必须登记 pr_url 或 merge_commit')
            unfinished_deps = [d for d in task.get('dependencies', []) if by_id[d]['status'] != '已合入']
            if unfinished_deps:
                raise AssertionError(f'{tid}: 前置依赖尚未合入：{unfinished_deps}')
            for child in task.get('required_children', []):
                if child not in by_id or by_id[child]['status'] != '已合入':
                    raise AssertionError(f'{tid}: 必需子任务未合入 {child}')

        progress_path = TASKS_DIR / tid / 'progress.md'
        if not progress_path.exists():
            raise AssertionError(f'{tid}: 缺少独立进度文档 {progress_path.relative_to(ROOT)}')

        # 防膨胀与废弃词提示
        if task['_raw_bytes'] > max_task_bytes:
            warnings.append(f'{tid}: task.json 体积 {task["_raw_bytes"]}B 超过建议上限 {max_task_bytes}B')
        prog_bytes = progress_path.stat().st_size
        if prog_bytes > max_progress_bytes:
            warnings.append(f'{tid}: progress.md 体积 {prog_bytes}B 超过建议上限 {max_progress_bytes}B，建议滚存旧记录至 history/')
        if status != '已合入':
            for term in deprecated_terms:
                if term and term in task['_raw_text']:
                    warnings.append(f'{tid}: task.json 仍包含已废弃设定词 "{term}"')

    # DAG 环检测
    visited, active = set(), set()

    def visit(tid):
        if tid in active:
            raise AssertionError(f'检测到依赖循环：{tid}')
        if tid in visited:
            return
        active.add(tid)
        for dep in by_id[tid].get('dependencies', []):
            visit(dep)
        active.remove(tid)
        visited.add(tid)

    for tid in by_id:
        visit(tid)

    overview_path = ROOT / '00-创作总控.md'
    max_overview_lines = config.get('max_overview_lines', 200)
    if overview_path.exists():
        line_count = len(overview_path.read_text(encoding='utf-8').splitlines())
        if line_count > max_overview_lines:
            warnings.append(f'00-创作总控.md 当前 {line_count} 行，超过建议上限 {max_overview_lines} 行，建议滚存旧卷记录至 logs/')

    memory_dir = ROOT / 'memory'
    max_memory_lines = config.get('max_memory_lines', 150)
    if memory_dir.exists():
        for mem_file in sorted(memory_dir.glob('*.md')):
            m_lines = len(mem_file.read_text(encoding='utf-8').splitlines())
            if m_lines > max_memory_lines:
                warnings.append(
                    f'{mem_file.relative_to(ROOT)} 当前 {m_lines} 行，超过岗位记忆上限 {max_memory_lines} 行，请合并提纯或归档至 logs/memory-archive/'
                )

    return warnings


def _esc(text):
    return str(text).replace('|', r'\|').replace('\n', ' ')


def render(tasks, config):
    by_id = {t['id']: t for t in tasks}
    counts = Counter(t['status'] for t in tasks)
    policy_label = (
        'L2 单章经责编 PASS + CI 全绿后可由主编合并；L3 改总纲/卷纲/核心设定/旧章必须人类总编合并'
        if config.get('l2_merge_policy') == 'chief_editor'
        else '所有 L2/L3 PR 均必须由人类总编审批合并'
    )

    lines = [
        f"# 《{config['book_title']}》编辑部创作看板",
        '',
        '> 由 `scripts/manage_novel_tasks.py` 自动生成。唯一状态源为各任务目录的 `task.json`，请勿手改本文件。',
        '',
        f"- **创作目标**：{config['goal']}",
        f'- **合并闸门策略**：{policy_label}',
        '',
        '| 总任务 | ' + ' | '.join(STATES) + ' |',
        '|---:|' + '---:|' * len(STATES),
        f'| {len(tasks)} | ' + ' | '.join(str(counts[s]) for s in STATES) + ' |',
        '',
    ]

    # 待审稿 & 待终审合并队列
    review_queue = [t for t in tasks if t['status'] in ('待审稿', '待终审合并')]
    blocked_queue = [t for t in tasks if t['status'] == '阻塞']

    lines += ['## 待审稿 / 待终审合并队列', '']
    if review_queue:
        lines += ['| 任务 | 状态 | 风险 | 分支 | 当前负责人 | 下一步 |', '|---|---|---|---|---|---|']
        for t in review_queue:
            lines.append(
                f"| [{t['id']} {_esc(t['title'])}]({t['id']}/README.md) | {t['status']} | {t.get('risk_tier', 'L2')} | `{_esc(t.get('branch') or '-')}` | {_esc(t.get('owner') or '未登记')} | {_esc(t['next_action'])} |"
            )
    else:
        lines.append('- 当前无待审稿或待终审合并任务。')
    lines.append('')

    lines += ['## 当前阻塞项', '']
    if blocked_queue:
        lines += ['| 任务 | 风险 | 负责人 | 阻断原因 | 下一步 |', '|---|---|---|---|---|']
        for t in blocked_queue:
            lines.append(
                f"| [{t['id']} {_esc(t['title'])}]({t['id']}/README.md) | {t.get('risk_tier', 'L2')} | {_esc(t.get('owner') or '未登记')} | {_esc(t.get('blocker', ''))} | {_esc(t['next_action'])} |"
            )
    else:
        lines.append('- 当前全局阻塞为 0。')
    lines.append('')

    lines += ['## 可立即推进（依赖已合入）', '']
    ready_tasks = [
        t for t in tasks
        if t['status'] == '待开始' and all(by_id[d]['status'] == '已合入' for d in t.get('dependencies', []))
    ]
    if ready_tasks:
        for t in ready_tasks:
            lines.append(
                f"- [{t['id']} {t['title']}]({t['id']}/README.md)（{t.get('risk_tier', 'L2')}，分支 `{t.get('branch') or '待定'}`）：{t['next_action']}"
            )
    else:
        lines.append('- 当前无新的待开始任务。')
    lines.append('')

    phase_order = list(config.get('phases') or [])
    for t in tasks:
        if t['phase'] not in phase_order:
            phase_order.append(t['phase'])

    for phase in phase_order:
        phase_tasks = [t for t in tasks if t['phase'] == phase]
        if not phase_tasks:
            continue
        lines += [
            f'## {phase}',
            '',
            '| 任务 | 状态 | 风险 | 分支 | 当前负责人 | 前置依赖 | 下一步 |',
            '|---|---|---|---|---|---|---|',
        ]
        for t in phase_tasks:
            deps = '、'.join(t.get('dependencies', [])) or '无'
            owner = t.get('owner') or '待分配'
            branch = t.get('branch') or '-'
            lines.append(
                f"| [{t['id']} {_esc(t['title'])}]({t['id']}/README.md) | {t['status']} | {t.get('risk_tier', 'L2')} | `{_esc(branch)}` | {_esc(owner)} | {_esc(deps)} | {_esc(t['next_action'])} |"
            )
        lines.append('')

    (TASKS_DIR / 'README.md').write_text('\n'.join(lines).rstrip() + '\n', encoding='utf-8')

    for t in tasks:
        directory = TASKS_DIR / t['id']
        card = [
            f"# {t['id']} {t['title']}",
            '',
            '> 由 `scripts/manage_novel_tasks.py` 从 `task.json` 自动生成，请勿直接修改本文件。',
            '',
            f"- **状态**：{t['status']}",
            f"- **风险级别**：{t.get('risk_tier', 'L2')}",
            f"- **卷/阶段**：{t['phase']}",
            f"- **目标分支**：`{t.get('branch') or '待定'}`",
            f"- **正文文件**：`{t.get('chapter_file') or '无（非正文章节卡）'}`",
            f"- **当前负责人**：{t.get('owner') or '待分配'}",
            f"- **执笔作者**：{t.get('author') or '待分配'}",
            f"- **独立责编**：{t.get('reviewer') or '待分配'}",
            f"- **PR 链接**：{t.get('pr_url') or '暂无'}",
            f"- **更新日期**：{t.get('updated_at', '未记录')}",
            f"- **前置依赖**：{'、'.join(t.get('dependencies', [])) or '无'}",
            f"- **修改/交付边界**：{t['change_boundary']}",
            '',
            '## 目标与范围',
            '',
            t['scope'],
            '',
            '## 验收标准',
            '',
        ]
        card += [f'- [ ] {c}' for c in t['acceptance']]
        card += [
            '',
            '> 实际放行以 `lint_novel.py`、责编 `review_receipt.json`（`PASS`）与助手 `sync_receipt.json` 为准，不可口头宣告完成。',
            '',
            '## 交付物',
            '',
        ]
        card += [f'- {a}' for a in t['artifacts']]
        card += ['', '## 输入与留证文件', '']
        refs = t.get('inputs', []) + t.get('evidence', [])
        if refs:
            card += [f'- [{p}](../../{p})' for p in refs]
        else:
            card.append('- 暂无')
        if t.get('blocker'):
            card += ['', '## 当前阻塞', '', t['blocker']]
        if t.get('review_note'):
            card += ['', '## 审稿与终审结论', '', t['review_note']]
        card += [
            '',
            '## 下一步',
            '',
            t['next_action'],
            '',
            '## 关联文档',
            '',
            '- [进度与交接](progress.md)',
            '- [状态源文件](task.json)',
            '- [全局创作看板](../README.md)',
        ]
        (directory / 'README.md').write_text('\n'.join(card).rstrip() + '\n', encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='仅校验任务卡与写审分离硬锁，不改写看板')
    parser.add_argument('--strict-warnings', action='store_true', help='将防膨胀/废弃词 Warning 视为非零退出错误')
    args = parser.parse_args(argv)

    config = load_project_config()
    tasks = read_tasks(config)
    if not tasks:
        raise AssertionError(f'在 {TASKS_DIR} 下未找到任何 {config["task_prefix"]}-*/task.json')
    warnings = validate(tasks, config)
    if not args.check:
        render(tasks, config)

    counts = dict(Counter(t['status'] for t in tasks))
    print(f'小说任务校验通过：{len(tasks)} 项；状态：{counts}')
    if warnings:
        print(f'治理提醒（{len(warnings)} 项）：')
        for w in warnings:
            print(f'  - [WARN] {w}')
        if args.strict_warnings:
            sys.exit(2)


if __name__ == '__main__':
    main()

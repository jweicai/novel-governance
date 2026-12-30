#!/usr/bin/env python3
"""小说文风去 AI 味与追踪台账联动 Linter（仅依赖 Python 3 标准库）。

支持三种运行方式：
1. 本地检查指定章节：python3 scripts/lint_novel.py --files 正文/第002章_白灯笼.md
2. PR / 分支差异检查：python3 scripts/lint_novel.py --base origin/main
   - 自动仅对本次改动或新增的正文做文风硬检查；
   - 若改动了正文，同时核查是否同步更新了追踪台账目录（如 追踪/）。
3. 全书扫描：python3 scripts/lint_novel.py
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT / 'tasks' / 'style-lint.json'

DEFAULT_CONFIG = {
    'chapters_dir': '正文',
    'trackers_dir': '追踪',
    'required_trackers_on_chapter_change': [],
    'require_any_tracker_on_chapter_change': True,
    'tracker_check_severity': 'warn',
    'min_chars': 1500,
    'max_chars': 6000,
    'max_paragraph_chars': 260,
    'max_dialogue_tags_per_chapter': 6,
    'dialogue_tag_patterns': ['说道', '问道', '冷笑道', '笑道', '怒道', '低声道', '沉声道'],
    'banned_punctuation': ['——', '—', '--', '……'],
    'banned_phrases': [
        '眼中闪过一丝',
        '嘴角勾起一抹',
        '深吸一口气',
        '瞳孔微缩',
        '心头一震',
        '语气毫无波澜',
        '这一刻终于明白',
        '他不知道的是',
        '她不知道的是',
        '带着一丝',
        '声音不大，却带着',
    ],
    'banned_regexes': [
        {
            'name': '不是A而是B套话',
            'pattern': r'不是[^，。！？\n]{1,18}[，,]?\s*而是',
        },
        {
            'name': '他/她知道或意识到心理直白旁白',
            'pattern': r'[他她]清楚地?(?:知道|意识到)|[他她](?:知道|意识到)[，,]',
        },
    ],
    'banned_words': [
        '不由得',
        '缓缓',
        '微微',
        '轻轻',
        '淡淡',
        '仿佛',
        '犹如',
        '宛若',
    ],
    'banned_words_severity': 'error',
    'allowlist_patterns': [],
}


def load_config(config_path):
    cfg = dict(DEFAULT_CONFIG)
    if config_path and config_path.exists():
        user_cfg = json.loads(config_path.read_text(encoding='utf-8'))
        cfg.update(user_cfg)
    return cfg


def count_chinese_and_word_chars(text):
    """统计正文字数（去除 Markdown 标题行与空白）。"""
    body_lines = [line for line in text.splitlines() if not line.lstrip().startswith('#')]
    body = ''.join(body_lines)
    body = re.sub(r'\s+', '', body)
    return len(body)


def get_git_changed_files(base_ref):
    cmd = ['git', '-c', 'core.quotepath=false', 'diff', '--name-only', '--diff-filter=ACMR', f'{base_ref}...HEAD']
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        # 退化到工作区对比（例如尚无共同提交或本地未 commit 改动）
        cmd_fallback = ['git', '-c', 'core.quotepath=false', 'diff', '--name-only', '--diff-filter=ACMR', base_ref]
        proc = subprocess.run(cmd_fallback, cwd=ROOT, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f'无法获取相对 {base_ref} 的变更文件：{proc.stderr.strip()}')
    files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    # 同时纳入本地未提交改动（含 untracked）方便本地预检
    untracked = subprocess.run(
        ['git', '-c', 'core.quotepath=false', 'ls-files', '--others', '--exclude-standard'],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if untracked.returncode == 0:
        for line in untracked.stdout.splitlines():
            p = line.strip()
            if p and p not in files:
                files.append(p)
    return files


def lint_file(rel_path, cfg):
    abs_path = ROOT / rel_path
    text = abs_path.read_text(encoding='utf-8')
    lines = text.splitlines()
    issues = []

    allow_res = [re.compile(p) for p in cfg.get('allowlist_patterns', [])]
    banned_regexes = [
        (item['name'], re.compile(item['pattern']))
        for item in cfg.get('banned_regexes', [])
    ]
    word_sev = cfg.get('banned_words_severity', 'error').upper()
    if word_sev not in ('ERROR', 'WARN'):
        word_sev = 'ERROR'

    dialogue_tag_hits = []

    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith('#') or stripped.startswith('<!--'):
            continue

        # 允许通过白名单正则豁免特定行
        if any(rx.search(line) for rx in allow_res):
            continue

        # 1. 禁用标点
        for token in cfg.get('banned_punctuation', []):
            if token and token in line:
                issues.append({
                    'severity': 'ERROR',
                    'rule': 'banned_punctuation',
                    'file': str(rel_path),
                    'line': lineno,
                    'token': token,
                    'message': f'正文中禁止使用标点 "{token}"',
                    'excerpt': stripped[:80],
                })

        # 2. 禁用短语/AI 套话
        for phrase in cfg.get('banned_phrases', []):
            if phrase and phrase in line:
                issues.append({
                    'severity': 'ERROR',
                    'rule': 'banned_phrase',
                    'file': str(rel_path),
                    'line': lineno,
                    'token': phrase,
                    'message': f'命中禁用 AI 味句式/短语 "{phrase}"',
                    'excerpt': stripped[:80],
                })

        # 3. 禁用正则句式
        for name, rx in banned_regexes:
            m = rx.search(line)
            if m:
                issues.append({
                    'severity': 'ERROR',
                    'rule': 'banned_regex',
                    'file': str(rel_path),
                    'line': lineno,
                    'token': m.group(0),
                    'message': f'命中禁用句式 [{name}]："{m.group(0)}"',
                    'excerpt': stripped[:80],
                })

        # 4. 禁用高频 AI 词汇
        for word in cfg.get('banned_words', []):
            if word and word in line:
                issues.append({
                    'severity': word_sev,
                    'rule': 'banned_word',
                    'file': str(rel_path),
                    'line': lineno,
                    'token': word,
                    'message': f'命中高频 AI 味词汇 "{word}"，请改用具体动作或感官白描',
                    'excerpt': stripped[:80],
                })

        # 5. 超长段落提醒
        max_para = cfg.get('max_paragraph_chars', 260)
        if max_para and len(stripped) > max_para:
            issues.append({
                'severity': 'WARN',
                'rule': 'long_paragraph',
                'file': str(rel_path),
                'line': lineno,
                'token': f'{len(stripped)}字',
                'message': f'单段长度 {len(stripped)} 字超过建议上限 {max_para} 字，建议拆分以保持长短错落',
                'excerpt': stripped[:60] + '…',
            })

        # 6. 对话标签计数
        for tag in cfg.get('dialogue_tag_patterns', []):
            if tag and tag in line:
                dialogue_tag_hits.append((lineno, tag))

    # 全章统计检查
    char_count = count_chinese_and_word_chars(text)
    min_chars = cfg.get('min_chars', 0)
    max_chars = cfg.get('max_chars', 0)
    if min_chars and char_count < min_chars:
        issues.append({
            'severity': 'WARN',
            'rule': 'char_count_low',
            'file': str(rel_path),
            'line': 1,
            'token': f'{char_count}字',
            'message': f'全章字数 {char_count} 低于建议下限 {min_chars} 字',
            'excerpt': '',
        })
    if max_chars and char_count > max_chars:
        issues.append({
            'severity': 'WARN',
            'rule': 'char_count_high',
            'file': str(rel_path),
            'line': 1,
            'token': f'{char_count}字',
            'message': f'全章字数 {char_count} 高于建议上限 {max_chars} 字',
            'excerpt': '',
        })

    max_tags = cfg.get('max_dialogue_tags_per_chapter', 6)
    if max_tags is not None and len(dialogue_tag_hits) > max_tags:
        sample = ', '.join(f'L{ln}:{tg}' for ln, tg in dialogue_tag_hits[:8])
        issues.append({
            'severity': 'WARN',
            'rule': 'dialogue_tags',
            'file': str(rel_path),
            'line': dialogue_tag_hits[0][0],
            'token': f'{len(dialogue_tag_hits)}次',
            'message': f'对话标签（说道/问道等）出现 {len(dialogue_tag_hits)} 次（上限 {max_tags}），建议改用动作接对话（{sample}）',
            'excerpt': '',
        })

    return char_count, issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG_PATH, help='文风规则配置文件路径')
    parser.add_argument('--files', nargs='*', help='指定待检查的正文文件路径（相对于仓库根目录）')
    parser.add_argument('--base', help='按 git diff <base>...HEAD 仅检查本次分支新增或改动的正文，并核查追踪台账联动')
    parser.add_argument('--strict', action='store_true', help='将 WARN 也视为非零退出错误')
    parser.add_argument('--json', action='store_true', help='输出机器可读 JSON 报告')
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    chapters_dir = cfg.get('chapters_dir', '正文').rstrip('/')
    trackers_dir = cfg.get('trackers_dir', '追踪').rstrip('/')

    target_chapters = []
    tracker_issues = []

    if args.files:
        for f in args.files:
            p = Path(f)
            if p.is_absolute():
                p = p.relative_to(ROOT)
            if (ROOT / p).exists():
                target_chapters.append(p)
            else:
                raise FileNotFoundError(f'找不到待检查文件：{f}')
    elif args.base:
        changed = get_git_changed_files(args.base)
        chapter_prefix = chapters_dir + '/'
        tracker_prefix = trackers_dir + '/'
        target_chapters = [
            Path(f) for f in changed
            if f.startswith(chapter_prefix) and f.endswith('.md') and (ROOT / f).exists()
        ]
        changed_trackers = [f for f in changed if f.startswith(tracker_prefix) and f.endswith('.md')]
        if target_chapters:
            sev = cfg.get('tracker_check_severity', 'warn').upper()
            if sev not in ('ERROR', 'WARN'):
                sev = 'WARN'
            req_list = cfg.get('required_trackers_on_chapter_change', [])
            if req_list:
                missing = [req for req in req_list if req not in changed]
                if missing:
                    tracker_issues.append({
                        'severity': sev,
                        'rule': 'tracker_sync',
                        'file': trackers_dir,
                        'line': 0,
                        'token': ','.join(missing),
                        'message': f'本次改动了正文，但未同步更新必需追踪台账：{missing}',
                        'excerpt': '',
                    })
            elif cfg.get('require_any_tracker_on_chapter_change', True) and not changed_trackers:
                tracker_issues.append({
                    'severity': sev,
                    'rule': 'tracker_sync',
                    'file': trackers_dir,
                    'line': 0,
                    'token': trackers_dir,
                    'message': f'本次改动了正文（{len(target_chapters)} 篇），但未见 {trackers_dir}/ 下台账同步更新（伏笔/时间线/角色状态）',
                    'excerpt': '',
                })
    else:
        chap_root = ROOT / chapters_dir
        if chap_root.exists():
            target_chapters = sorted(p.relative_to(ROOT) for p in chap_root.glob('*.md'))

    all_issues = list(tracker_issues)
    stats = {}
    for rel_path in target_chapters:
        chars, file_issues = lint_file(rel_path, cfg)
        stats[str(rel_path)] = chars
        all_issues.extend(file_issues)

    errors = [i for i in all_issues if i['severity'] == 'ERROR']
    warns = [i for i in all_issues if i['severity'] == 'WARN']

    if args.json:
        print(json.dumps({
            'checked_chapters': [str(p) for p in target_chapters],
            'char_counts': stats,
            'error_count': len(errors),
            'warn_count': len(warns),
            'issues': all_issues,
        }, ensure_ascii=False, indent=2))
    else:
        if not target_chapters:
            print('文风 Linter：本次无新增或改动的正文文件需要检查。')
        else:
            print(f'文风 Linter 已检查 {len(target_chapters)} 篇正文：')
            for fname, count in stats.items():
                print(f'  - {fname}（约 {count} 字）')
        for item in all_issues:
            loc = f"{item['file']}:{item['line']}" if item['line'] else item['file']
            print(f"  [{item['severity']}] {loc} ({item['rule']}): {item['message']}")
            if item['excerpt']:
                print(f"          > {item['excerpt']}")
        print(f'汇总：ERROR {len(errors)} 项，WARN {len(warns)} 项。')

    if errors:
        sys.exit(1)
    if args.strict and warns:
        sys.exit(2)


if __name__ == '__main__':
    main()

"""Offline replay by default. --collect sends only study drafts to omp. See docs/research/writing-utility.md."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import tomllib

from writing_study import HERE, MODELS, chat, rows
from replica.revision import GUIDANCE, apply_edits, numbered
from replica.linter import verify_edit

EDITOR = MODELS[0]
JUDGE = MODELS[2]


def cached(root, name, model, prompt, collect):
    file = root / (name + '.json')
    key = hashlib.sha256((model + prompt).encode()).hexdigest()
    if file.exists():
        saved = json.loads(file.read_text())
        if saved['sha256'] == key:
            return saved['response']
        # Preserve the original votes when a changed guard alters the compared drafts.
        file = root / f'{name}-{key[:12]}.json'
        if file.exists():
            saved = json.loads(file.read_text())
            if saved['sha256'] != key:
                raise ValueError('Inputs changed: ' + name)
            return saved['response']
    if not collect:
        raise FileNotFoundError(file)
    response = chat(model, prompt)
    file.write_text(json.dumps(dict(sha256=key, model=model, response=response), ensure_ascii=False, indent=2) + '\n')
    print('saved', name, flush=True)
    return response


def edit_group(root, name, items, collect):
    inputs = {k: [scene, numbered(text)] for k, (scene, _, text) in items.items()}
    prompt = GUIDANCE + '\n以下各题独立，值为场景和带行号的原稿。外层按题号返回，每题值为上述对象。\n' + json.dumps(inputs, ensure_ascii=False)
    plans = cached(root, 'edit-' + name, EDITOR, prompt, collect)
    if plans.keys() != items.keys():
        raise ValueError('Missing edit results: ' + name)
    results = {}
    for key, (_, _, source) in items.items():
        try:
            revision = apply_edits(source, plans[key])
        except ValueError as exc:
            results[key] = {'error': str(exc), 'text': source}
        else:
            results[key] = revision
    return results


def compare(root, name, cases, collect):
    # Each ID represents one task. Identical strings are ties without a call.
    order = random.Random(742)
    reverse = {k: order.choice([True, False]) for k in cases}
    outcomes = {k: 'same' for k, (_, a, b) in cases.items() if a == b}
    changed = [k for k in cases if k not in outcomes]
    if not changed:
        return outcomes, {}
    votes = {}
    for side in (0, 1):
        inputs = {}
        for key in changed:
            task, a, b = cases[key]
            if reverse[key] ^ bool(side):
                a, b = b, a
            inputs[key] = dict(task=task, A=a, B=b)
        prompt = ('逐题独立盲评两篇中文稿。以任务事实为准，首先避免遗漏、捏造、逆转归因或强度；其次看读者能否直接使用、自然清楚、没有多余套话。不要偏好长或短、格式或位置。相当选 T。两篇均有严重问题可选 X。给出每一版是否实质歪曲或遗漏事实。仅输出题号映射到 ["A或B或T或X",A有事实问题的布尔值,B有事实问题的布尔值,"简短理由"] 的 JSON 对象。\n' + json.dumps(inputs, ensure_ascii=False))
        response = cached(root, f'vote-{name}-{side}', JUDGE, prompt, collect)
        if response.keys() != inputs.keys():
            raise ValueError('Incomplete votes: ' + name)
        for k, (vote, bad_a, bad_b, reason) in response.items():
            if vote not in ('A', 'B', 'T', 'X') or type(bad_a) is not bool or type(bad_b) is not bool or not reason:
                raise ValueError('Malformed vote: ' + k)
            if reverse[k] ^ bool(side):
                vote = {'A': 'B', 'B': 'A'}.get(vote, vote)
                bad_a, bad_b = bad_b, bad_a
            votes.setdefault(k, []).append((vote, bad_a, bad_b))
    for k, (first, second) in votes.items():
        outcomes[k] = first[0] if first[0] == second[0] else 'split'
    return outcomes, {k: v for k, v in votes.items() if any(a or b for _, a, b in v)}


def study_groups():
    groups = {}
    for n, model, style, scene, task, source in rows(HERE / 'writing_runs'):
        if n % 3 == 0:
            groups.setdefault(model + '-' + style, {})[str(n)] = (scene, task, source)
    bench_root = HERE.parent
    manifest = tomllib.loads((bench_root / 'manifest.toml').read_text())
    groups['public'] = {d['id']: ('general', '技术文档校对', (bench_root / d['path']).read_text())
                        for d in manifest['human_clean'] if d['source_type'] == 'pre_llm_open'}
    return groups


def evaluate(args, job) -> dict:
    name, items = job
    revised = edit_group(args.root, name, items, args.collect)
    cases = {k: (task, revised[k]['text'], src) for k, (_, task, src) in items.items()}
    votes, risks = compare(args.root, name, cases, args.collect) if name != 'public' else ({}, {})
    return dict(total=len(items), changed=sum(a != b for _, a, b in cases.values()),
                applied=sum(len(r.get('applied', [])) for r in revised.values()),
                errors={k: v['error'] for k, v in revised.items() if 'error' in v},
                retained=sum(len(r.get('retained', [])) for r in revised.values()),
                gate_failed=[k for k, (_, a, b) in cases.items() if not verify_edit(b, a)['ok']],
                votes=votes, counts=Counter(votes.values()), risks=risks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--collect', action='store_true')
    parser.add_argument('--summary', action='store_true', help='Aggregate by condition and independent task, not vote order.')
    args = parser.parse_args()
    if args.collect:
        args.root.mkdir(parents=True, exist_ok=True)
    groups = study_groups()
    with ThreadPoolExecutor(3) as pool:
        report = dict(zip(groups, pool.map(lambda job: evaluate(args, job), groups.items())))
    if args.summary:
        for style in ('natural', 'stress', 'direct', 'public'):
            parts = [v for name, v in report.items() if name == style or name.endswith('-' + style)]
            totals = Counter()
            tasks = Counter()
            for part in parts:
                totals.update(part['counts'])
                totals.update({k: part[k] for k in ('total', 'changed', 'retained', 'applied')})
                totals['failed'] += len(part['errors']) + len(part['gate_failed'])
                for tid, vote in part['votes'].items():
                    tasks[tid] += (vote == 'A') - (vote == 'B')
            print(style, dict(totals), 'net wins by task', dict(tasks))
        raise SystemExit(0)
    print(json.dumps(report, ensure_ascii=False))

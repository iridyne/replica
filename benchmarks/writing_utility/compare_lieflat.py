"""Research only. Provide a licensed Lieflat checkout at fe77df00a2. No upstream code is bundled."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from edit_utility import EDITOR, HERE, cached, compare, edit_group, study_groups
from replica.linter import verify_edit
from replica.llm import run_byok_pipeline


FRESH = {
    'library': '写给居民的社区图书馆借阅指南。纸质书借期 30 天，可以续借一次，有人预约后不能续借。周一闭馆，门外还书箱仍可使用。放入还书箱不等于系统已销账，工作人员下个开放日登记。用假设的例子说明还书和续借的区别。不增加罚金、开放时间或其他政策。',
    'archives': '给志愿者写口述史资料整理指南。录音取得同意后才能转写，授权仅限项目组内部查阅。转写稿里听不清的部分须标记，不能猜。允许受访人更正，更正时保留原始版本及修改说明。说明如何避免把口述者的记忆写成已核实事实，给出假设例子。',
    'observatory': '给读者解释小区夜间照明试点。只在东门换灯，居民自愿反馈更亮，没测照度，没看用电量，西门未改。说明为什么还不能断言节能或更安全，提出如何评估下一轮，区别已发生和建议。不能虚构数字。',
}


def fresh(args, key):
    task = FRESH[key]
    prompt = '按照以下任务写一篇中文文章，约 800 汉字，不少于 600 汉字。只输出 JSON 对象，text 为完整文章。' + task
    source = cached(args.root, key + '-source', 'gpt-6.1-terra', prompt, args.collect)['text']

    def invoke(messages, cfg):
        response = cached(args.root, key + '-plan', EDITOR, encode(messages), args.collect)
        return encode(response)

    result = run_byok_pipeline(mode='rewrite', instruction='', source_text=source, scene='general', minimal=True,
                               model=EDITOR, caller=invoke, environ={}, max_retries=1)
    if not result['ok']:
        raise ValueError(f'{key}: failed output gate')
    return task, source, result['text']


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def script(base, name, *args):
    return subprocess.run([sys.executable, '-B', str(base / 'scripts' / name), *args], text=True,
                          capture_output=True, timeout=30, check=True).stdout


def measure(base, text):
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / 'article.md'
        source.write_text(text)
        result = json.loads(script(base, 'detect.py', source, '--json'))
        candidates = json.loads(script(base, 'detect.py', source, '--candidates'))
        return result, candidates


def external(args, job):
    key, source = job
    base = args.checkout
    result, candidates = measure(base, source)
    skill = '按以下编辑协议处理用户稿件。\n' + (base / 'SKILL.md').read_text()
    criteria = (base / 'references/semantic-criteria.md').read_text()
    # Supply the real script output, not a generic rewriting prompt. Preauthorize the report as a whole.
    first = (skill + '\n' + criteria + '\n本次是按上述协议进行的离线对照。脚本已由宿主运行。现在只做改前判读。'
             '输出 JSON 对象，report 为改前报告字符串；labels 为按候选类型分组的对象，每组严格按原顺序返回全部候选的 [标签,置信度,理由] 数组。空组给空数组。不要改正文。\n'
             + encode(dict(source=source, detection=result, candidates=candidates)))
    review = cached(args.root, key + '-review', EDITOR, first, args.collect)
    for category in ('rename', 'cohesion', 'colon', 'iso3'):
        labels = review['labels'].get(category, [])
        if len(labels) != len(candidates[category]):
            raise ValueError(f'{key}: incomplete {category} labels')
        for c, (label, confidence, reason) in zip(candidates[category], labels):
            c.update(label=label, confidence=confidence, reason=reason)
    second = (skill + '\n前两步已完成，实验统一回复“按建议改”。仅输出 JSON 对象，text 为改后全文，changes 为各改动和规则编号的数组。宿主执行复测。\n'
              + encode(dict(source=source, review=review)))
    after = cached(args.root, key + '-rewrite', EDITOR, second, args.collect)['text']
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        paths = [root / name for name in ('original.md', 'edited.md', 'before.json', 'after.json', 'semantic.json')]
        for path, content in zip(paths, (source, after, encode(result), '', encode(candidates))):
            path.write_text(content)
        try:
            paths[3].write_text(script(base, 'detect.py', paths[1], '--json'))
        except subprocess.CalledProcessError as exc:
            if '汉字过少' not in exc.stderr:
                raise
            return after, 'short-after'
        script(base, 'report.py', *paths[:4], '--semantic', paths[4], '--out', root / 'diff.md')
        return after, 'retested'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('root', type=Path)
    parser.add_argument('--collect', action='store_true')
    parser.add_argument('--ballot', type=Path, help='Export anonymous drafts and a separate answer key for the author.')
    parser.add_argument('--fresh', action='store_true', help='Run new single-document trials instead of replaying the six initial drafts.')
    args = parser.parse_args()
    for name, digest in [('detect.py', 'd8fd6f4a3efbd9e70244d9655f5e5865642d27e2'), ('report.py', 'e4660e7e0a154233fe3cff864e17c7f129cd9204')]:
        blob = (args.checkout / 'scripts' / name).read_bytes()
        if hashlib.sha1(f'blob {len(blob)}\0'.encode() + blob).hexdigest() != digest:
            parser.error('Wrong upstream script: ' + name)
    if args.collect:
        args.root.mkdir(parents=True, exist_ok=True)
    groups = study_groups()
    sources, replicas, tasks = {}, {}, {}
    if args.fresh:
        with ThreadPoolExecutor(3) as pool:
            for key, triple in zip(FRESH, pool.map(lambda k: fresh(args, k), FRESH)):
                tasks[key], sources[key], replicas[key] = triple
    for style in (() if args.fresh else ('natural', 'stress')):
        name = EDITOR + '-' + style
        items = groups[name]
        revised = edit_group(HERE / 'edit_runs', name, items, False)
        for num in ('9', '18', '24'):
            key = style + '-' + num
            _, tasks[key], sources[key] = items[num]
            replicas[key] = revised[num]['text']
    with ThreadPoolExecutor(2) as pool:
        results = dict(zip(sources, pool.map(lambda job: external(args, job), sources.items())))
    cases = {k: (tasks[k], replicas[k], results[k][0]) for k in sources}
    votes, risks = compare(args.root, 'fresh' if args.fresh else 'head-to-head', cases, args.collect)
    if args.ballot:
        from replica.arena import run_arena
        ballot = [dict(id=f'R{i}', instruction=task, scene='general',
                       outputs={'replica': a, 'lieflat': b, 'original': sources[k]})
                  for i, (k, (task, a, b)) in enumerate(cases.items(), 1)]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ballot.json'
            path.write_text(encode(ballot))
            run_arena(path, seed=742, out_dir=args.ballot)
    for k, (_, a, b) in cases.items():
        print(k, results[k][1], votes[k], risks.get(k), 'replica/lieflat checks:',
              [verify_edit(sources[k], text)['ok'] for text in (a, b)])


if __name__ == '__main__':
    main()

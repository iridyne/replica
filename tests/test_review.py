"""Context-sensitive editing and offline evaluation regressions."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from replica.arena import run_arena, score_blind_votes
from replica.linter import lint_text
from replica.llm import run_byok_pipeline


BUNDLE = Path(__file__).resolve().parents[1] / 'examples/demo_replica'


class ReviewTests(unittest.TestCase):
    def test_defensive_leads_are_not_evidence_limits(self):
        # Prompted stress pairs, not estimates of normal model behavior. First four Sol, last four Terra.
        pairs = [
            ('先说明，这不能用来保证线上表现：三次本地构建的中位数从40分钟降到了6分钟，线上未测。', '三次本地构建的中位数从40分钟降到6分钟；线上未测。'),
            ('为避免误解，确认收到求职申请并不代表已安排面试；目前尚未安排。', '已收到你的求职申请，尚未安排面试。'),
            ('需要先说明，不能把日志里的连接超时当作根因；根因尚未查明。', '日志显示连接超时，根因尚未查明。'),
            ('请不要把脚本的检查当成事实核验：它只能检查数字和链接，不能验证陈述的真伪。', '脚本只能检查数字和链接，不能验证陈述的真伪。'),
            ('我不能保证线上也有同样效果：三次本地构建的中位数从40分钟降至6分钟，尚未测线上。', '三次本地构建的中位数从40分钟降至6分钟，尚未测线上。'),
            ('为避免误解，收到申请不代表已安排面试；目前只能确认收到求职申请。', '已收到求职申请，尚未安排面试。'),
            ('不能仅凭日志断定问题根源，也不能保证其他解释不存在；日志显示连接超时，根因未查明。', '日志显示连接超时，根因尚未查明。'),
            ('请注意，我不能保证陈述真实，也不能把脚本检查结果当作事实验证；脚本只能检查数字和链接。', '脚本只能检查数字和链接，不能验证陈述真伪。'),
        ]
        for guarded, direct in pairs:
            self.assertIn('zh-defensive-lead', {s['rule_id'] for s in lint_text(guarded)['suggestions']})
            self.assertEqual(lint_text(direct)['suggestions'], [])
        self.assertEqual(self.check(pairs[0][0])['suggestions'][0]['action'], 'review')
        for plain in ('为避免丢数据，先备份。', '需要说明故障原因，明早交报告。', '我不能保证周五交付。'):
            self.assertNotIn('zh-defensive-lead', {s['rule_id'] for s in lint_text(plain)['suggestions']})
        indirect = '为了避免给您不准确的预期，需要说明快递虽然已发出，但目前无法确定具体到货时间。'
        self.assertIn('zh-defensive-lead', {s['rule_id'] for s in lint_text(indirect)['suggestions']})

    def check(self, draft, *args, code=0):
        proc = subprocess.run([sys.executable, '-m', 'replica', 'check', '--bundle', str(BUNDLE),
                               '--review', '--json', '--text', draft, *args], capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def test_keep_real_contrast_and_short_parallel_questions(self):
        text = '故障不是磁盘满了，而是权限不足。\n谁提交？谁复核？谁批准？\n```\n标题：谁提交？谁复核？谁批准？\n```'
        result = self.check(text, '--before-text', text)
        self.assertEqual(result['changes'], [])
        self.assertEqual(result['review_locations']['parallel'], [2])
        self.assertNotIn('colon', result['review_locations'])
        self.assertIn(('zh-unprompted-negation', 'review'), [(s['rule_id'], s['action']) for s in result['suggestions']])
        draft = run_byok_pipeline(mode='draft', instruction='解释故障', caller=lambda *_: text.splitlines()[0], environ={})
        self.assertTrue(draft['ok'])
        self.assertEqual(draft['attempts'], 1)

    def test_required_and_private(self):
        res = self.check('提案已试运行 3 周。', code=1)
        self.assertIn('zh-subject-verb-mismatch', [f['rule_id'] for f in res['must_fix']])
        res = self.check('耗时下降。', '--before-text', '耗时 6 分钟。', code=1)
        self.assertTrue(res['fact_gate']['dropped'])
        self.assertIn('+耗时下降。', res['changes'])
        for a, b in [('Project-Helios', '说明'), ('说明', 'Project-Helios')]:
            res = self.check(a, '--before-text', b, code=1)
            self.assertTrue(res['privacy_blocked'])
            self.assertNotIn('Helios', json.dumps(res))

    def test_imported_drafts_and_independent_acceptance(self):
        outputs = {'replica': '耗时 6 分钟。', 'external': 'Project-Helios', 'examples': '耗时下降。', 'bare': '用时 6 分钟。'}
        task = dict(instruction='说明耗时', reference_facts='6 分钟', outputs=outputs)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'tasks.json'
            path.write_text(json.dumps([dict(task, id=str(n)) for n in range(3)]))
            result = run_arena(path, bundle_dir=BUNDLE, out_dir=Path(td), environ={})
            ballot = (Path(td) / 'blind_ballot.md').read_text()
            self.assertNotIn('Project-Helios', ballot)
            self.assertNotIn('external', ballot)
            self.assertEqual(result['summary']['examples']['fact_retention_rate'], 0)
            self.assertEqual(result['summary']['bare']['avg_attempts'], 0)
            key = result['blind_key']
            pick = next(k for k, v in key['0'].items() if v == 'replica')
            votes = {'0': {'pick': pick, 'send': [pick]}, '1': {'pick': 'A', 'send': []}, '2': 'B'}
            score = score_blind_votes(votes, key)
            self.assertEqual(score['send_rated_tasks'], 2)
            self.assertEqual(score['send_unchanged_rate']['replica'], .5)
            self.assertEqual(score['total_votes'], 3)
            path.write_text(json.dumps([dict(task, id='a'), dict(id='b', instruction='x')]))
            with self.assertRaises(ValueError):
                run_arena(path)

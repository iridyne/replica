import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from replica.indicators import measure


class IndicatorTests(unittest.TestCase):
    def test_nine_dimensions_and_constant_rhythm(self):
        text = ('# 起因\n故障不是磁盘满了，而是连接超时。\n\n核心在于：先查队列、磁盘、网络。\n'
                '## 过程\n这是一套能够帮助同事在不增加人手的情况下及时发现错误的工具。它像一位导师。\n'
                '## 结果\n谁提交？谁复核？谁批准？')
        m = measure(text)['metrics']
        self.assertEqual(len(m), 9)
        self.assertEqual(m['contrast']['lines'], [2])
        self.assertEqual(m['colon']['lines'], [4])
        self.assertEqual(m['modifier']['lines'], [6])
        self.assertEqual(m['logic']['lines'], [4])
        self.assertIsNone(m['logic']['longest_confirmed_chain'])
        self.assertEqual(m['sections']['headings'], 3)
        self.assertGreater(m['sections']['length_cv'], 0)
        self.assertEqual(m['parallel']['dense_lists'], 1)
        self.assertEqual(m['parallel']['triples'], 1)
        self.assertEqual(m['metaphor']['action'], 'author')
        self.assertEqual(m['metaphor']['lines'], [6])
        self.assertEqual(m['terminology']['lines'], [2, 6, 8])
        same = measure('谁提交？谁复核？谁批准？')['metrics']
        self.assertEqual(same['rhythm']['sentence_cv'], 0)
        self.assertIsNone(same['terminology']['mattr50'])
        self.assertIsNone(same['contrast']['per_1k'])
        repeated = measure('先备份。' * 80)['metrics']['terminology']
        self.assertAlmostEqual(repeated['mattr50'], .04)
        self.assertGreater(repeated['mtld'], 0)

    def test_excludes_specimens_and_never_joins_across_headings(self):
        text = ('---\n主题：参数\n---\n> 不是甲，而是乙。\n~~~\n示例：不是甲，而是乙。\n~~~\n'
                '| 列：值 |\n- 物品：图、表、文\n主题：例子\n“不是快，而是慢”\n'
                '时间是 15:30。\n\n第二段。\n\n第三段。\n\n## 断开\n第四段。\n\n第五段。')
        data = measure(text)
        m = data['metrics']
        self.assertEqual(m['contrast']['candidates'], 0)
        self.assertEqual(m['colon']['candidates'], 0)
        self.assertEqual(m['parallel']['dense_lists'], 0)
        ids = m['logic']['ids']
        self.assertEqual(len(ids), 3)
        args = {'sha256': data['sha256'], 'labels': dict.fromkeys(ids, 'linked')}
        self.assertEqual(measure(text, judgments=args)['metrics']['logic']['longest_confirmed_chain'], 2)
        args['labels'].pop(ids[1])
        merged = measure(text, judgments=args)['metrics']['logic']
        self.assertEqual(merged['longest_confirmed_chain'], 1)
        self.assertEqual(merged['pending'], 1)
        with self.assertRaises(ValueError):
            measure(text + '改', judgments=args)
        args['labels'][ids[1]] = 'unknown'
        with self.assertRaises(ValueError):
            measure(text, judgments=args)

    def test_decisions_and_personal_baseline_are_separate_from_gate(self):
        bundle = Path(__file__).resolve().parents[1] / 'examples/demo_replica'
        cmd = [sys.executable, '-m', 'replica', 'check', '--review', '--json', '--bundle', str(bundle),
               '--text', '核心在于：先复核。\n记录：已核对。', '--before-text', '先复核。']
        data = json.loads(subprocess.check_output(cmd))
        report = data['indicators']
        self.assertEqual(report['context']['author_baseline']['sentence_len_median'], 34)
        self.assertEqual(report['changes']['colon']['candidates'], [0, 2])
        self.assertEqual(len([s for s in data['suggestions'] if s['line'] == 1]), 1)
        self.assertIn('zh-colon-label-opener', data['suggestions'][0]['related_rules'])
        self.assertEqual(sorted(i for group in report['suggestion_indices'].values() for i in group), list(range(len(data['suggestions']))))
        first, second = report['metrics']['colon']['ids']
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'decisions.json'
            path.write_text(json.dumps({'sha256': report['sha256'], 'labels': {first: 'announcement', second: 'definition'}}))
            after = json.loads(subprocess.check_output(cmd + ['--judgments', str(path)]))
            self.assertTrue(after['ok'])
            self.assertEqual(after['indicators']['metrics']['colon']['confirmed_share'], .5)
        sms = json.loads(subprocess.check_output(cmd + ['--scene', 'sms']))
        self.assertEqual(sms['indicators']['context']['author_baseline'], {})

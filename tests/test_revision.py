import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from replica.linter import lint_text
from replica.llm import run_byok_pipeline
from replica.revision import apply_edits


BUNDLE = Path(__file__).resolve().parents[1] / 'examples' / 'demo_replica'


def edit(line, old, new):
    return dict(line=line, old=old, new=new, reason='去掉重复说明')


class MinimalRevisionTest(unittest.TestCase):
    def test_preserve_newlines_and_independent_lines(self):
        src = '先说明，结果未定。\r\n预计周三到。\r\n金额 7 元。\r\n链接 https://example.org/a'
        plan = {'edits': [edit(1, '先说明，', ''), edit(1, '结果', '时间'), edit(2, '预计', ''),
                          edit(3, '7', '8'), edit(4, '/a', '/b')]}
        result = apply_edits(src, plan)
        self.assertEqual(result['text'], src.replace('先说明，结果', '时间'))
        self.assertEqual([i['line'] for i in result['retained']], [2, 3, 4])
        self.assertEqual(apply_edits(src, {'edits': []})['text'], src)

    def test_only_optional_closing_offer_can_drop_condition(self):
        for phrase, keep in [('如果需要，我还可以帮你整理清单。', False),
                             ('如果签收，我会整理清单。', True), ('如果需要，我还可以整理 3 份清单。', True)]:
            src = '材料已送达。' + phrase
            result = apply_edits(src, {'edits': [edit(1, phrase, '')]})
            self.assertEqual(result['text'], src if keep else '材料已送达。')

    def test_structure_and_scope(self):
        for src, old, new in [('~~~python\n值 = 2\n~~~', '值', '数'), ('---\n标题: 原稿\n---', '标题', '题目'),
                              ('读者说“可能”。', '可能', '肯定'), ('# 先说明', '先说明', '说明'),
                              ('| 甲 | 乙 |', '乙', '丙'), ('若失败才能回滚。', '若失败才能', '直接'),
                              ('尚未确认。', '尚未', '已经'), ('`foo` 不变。', 'foo', 'bar'),
                              ('再抽查上下文。', '抽查', '逐处核对'), ('我参与迁移。', '参与', '主导'),
                              ('仅供您参考。', '您', '你'), ('It may fail.', 'may', 'will'),
                              ('数量从 2 到 8。', '2 到 8', '8 到 2'), ('未测线上。', '未测线上', '通过')]:
            with self.subTest(src=src):
                n = 2 if '\n' in src else 1
                result = apply_edits(src, {'edits': [edit(n, old, new)]})
                self.assertEqual(result['text'], src)
                self.assertEqual(result['applied'], [])

    def test_ambiguous_stale_or_overlapping(self):
        for changes in [[edit(0, '丁', '')], [edit(1, '甲', '')], [edit(1, '缺', '')],
                        [edit(1, '乙丙', '丙'), edit(1, '丙', '丁')], [edit(1, '乙', '\n')],
                        [edit(1, '甲甲乙丙', '')]]:
            with self.assertRaises(ValueError):
                apply_edits('甲甲乙丙', {'edits': changes})

    def test_local_json_and_privacy(self):
        with tempfile.TemporaryDirectory() as td:
            plan = Path(td) / 'edits.json'
            source = Path(td) / 'source.md'
            source.write_text('先说明，已签收。')
            for reason in ('开场重复', 'Project-Helios'):
                plan.write_text(json.dumps({'edits': [dict(edit(1, '先说明，', ''), reason=reason)]}))
                result = subprocess.run([sys.executable, '-m', 'replica', 'check', str(source), '--bundle', str(BUNDLE),
                                         '--edits', str(plan), '--json'], capture_output=True, text=True)
                self.assertEqual(result.returncode, int(reason == 'Project-Helios'))
                self.assertNotIn('Helios', result.stdout + result.stderr)
                if not result.returncode:
                    self.assertEqual(json.loads(result.stdout)['text'], '已签收。')
                self.assertEqual(source.read_text(), '先说明，已签收。')

    def test_model_edits_retry_against_original(self):
        replies = iter(['{"edits":[{}]}', json.dumps({'edits': [edit(1, '先说明，', '')]})])
        result = run_byok_pipeline(mode='rewrite', scene='general', minimal=True, instruction='',
                                   source_text='先说明，尚未确认。', caller=lambda *_: next(replies), environ={})
        self.assertEqual(result['text'], '尚未确认。')
        self.assertEqual(result['attempts'], 2)
        with self.assertRaisesRegex(ValueError, 'Privacy'):
            run_byok_pipeline(mode='rewrite', minimal=True, instruction='', bundle_dir=BUNDLE,
                              source_text='Project-Helios', caller=lambda *_: self.fail('sent private text'))

    def test_nonblocking_contextual_cues(self):
        for text, expected in [('如果需要，我还可以帮你整理清单。', 'zh-service-tail'),
                               ('您关注得非常细致！', 'zh-unearned-praise'),
                               ('我把两项分开写，是为了说明差异。', 'zh-edit-narration')]:
            result = lint_text(text)
            self.assertIn(expected, {s['rule_id'] for s in result['suggestions']})
            self.assertFalse(result['defects'])
        self.assertFalse(lint_text('如果需要补材料，我周五前发给你。')['suggestions'])

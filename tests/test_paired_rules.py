import json
import unittest

from benchmarks.paired_rules import paired_rules


ROW = dict(id='source-private', author='a', scene='sms', model='m', human='今天到。', generated='明天到。')


class PairedRulesTest(unittest.TestCase):
    def test_document_counts_and_privacy(self):
        hit = '[TODO secret] [TODO secret]'
        rows = [ROW, dict(ROW, id='2', human=hit), dict(ROW, id='3', generated=hit),
                dict(ROW, id='4', human=hit, generated=hit), dict(ROW, id='5', generated=hit)]
        result = paired_rules(rows)
        group, = result
        self.assertEqual(group['pairs'], 5)
        self.assertEqual(group['rules']['unfilled-placeholder'],
                         dict(human_only=1, generated_only=2, both=1, neither=1))
        output = json.dumps(result, ensure_ascii=False)
        for private in ('secret', ROW['id'], ROW['human'], ROW['generated']):
            self.assertNotIn(private, output)

    def test_register_and_group_boundaries(self):
        row = dict(ROW, generated='您好，明天到。')
        groups = paired_rules([row, dict(row, scene='email', id='2'), dict(ROW, model='n'),
                               dict(ROW, author='b', id='3')])
        counts = {(g['author'], g['scene'], g['model']): g['rules']['sms-formal-wrapper'] for g in groups}
        self.assertEqual(counts['a', 'sms', 'm']['generated_only'], 1)
        for key in [('a', 'email', 'm'), ('a', 'sms', 'n'), ('b', 'sms', 'm')]:
            self.assertEqual(counts[key]['neither'], 1)

    def test_reject_invalid_pairs(self):
        invalid = [[], {}, [None], [{}], [dict(ROW, generated=' ')], [dict(ROW, human=42)],
                   [dict(ROW, scene='unknown')], [ROW, dict(ROW, generated='换一个。')]]
        for changed in [dict(author='b'), dict(scene='email'), dict(human='换一个。')]:
            invalid.append([ROW, dict(ROW, model='n', **changed)])
        for rows in invalid:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                paired_rules(rows)

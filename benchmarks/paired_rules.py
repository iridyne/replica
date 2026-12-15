"""Compare document-level rule hits offline.

    PYTHONPATH=src python3 benchmarks/paired_rules.py pairs.json

Input: a nonempty JSON array of objects with nonblank string fields id, author,
scene, model, human and generated. Reuse a source id across
models only with identical author, scene and human text. Use anonymous labels.
Output: JSON groups with counts for every rule observed anywhere in the input.
Compare generated_only against human_only within each group, not across pooled
models sharing sources. No source ids, excerpts or document bodies are emitted.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from replica.linter import REGISTER_L1_LIMITS, lint_text
from replica.packer import SCENE_TO_REGISTER


def _hits(text: str, scene: str) -> set[str]:
    report = lint_text(text, register=SCENE_TO_REGISTER.get(scene, scene), plain_text=scene in ('email', 'sms', 'outreach', 'resume'))
    return {item['rule_id'] for track in ('defects', 'suggestions') for item in report[track]}


def _counts() -> dict[str, int]:
    return {'human_only': 0, 'generated_only': 0, 'both': 0}


def paired_rules(rows: list[dict]) -> list[dict]:
    if not isinstance(rows, list) or not rows:
        raise ValueError('expected a nonempty JSON array')
    sources = {}
    seen = set()
    groups = {}
    rules = set()
    fields = ('id', 'author', 'scene', 'model', 'human', 'generated')
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f'row {n}: expected an object')
        for field in fields:
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f'row {n}: expected nonblank string for {field}')
        source_id, author, scene, model, human, generated = (row[k] for k in fields)
        if SCENE_TO_REGISTER.get(scene, scene) not in REGISTER_L1_LIMITS:
            raise ValueError(f'row {n}: unknown scene')
        if (source_id, model) in seen:
            raise ValueError(f'row {n}: duplicate id/model pair')
        seen.add((source_id, model))
        source = (author, scene, human)
        if source_id not in sources:
            sources[source_id] = source, _hits(human, scene)
        original, h = sources[source_id]
        if original != source:
            raise ValueError(f'row {n}: inconsistent source for id')
        g = _hits(generated, scene)
        key = author, scene, model
        if key not in groups:
            groups[key] = {'author': author, 'scene': scene, 'model': model, 'pairs': 0, 'rules': defaultdict(_counts)}
        group = groups[key]
        group['pairs'] += 1
        for rule in h | g:
            rules.add(rule)
            counts = group['rules'][rule]
            outcome = 'generated_only' if rule not in h else 'human_only' if rule not in g else 'both'
            counts[outcome] += 1

    for rule in rules:
        for group in groups.values():
            counts = group['rules'][rule]
            counts['neither'] = group['pairs'] - sum(counts.values())
    return [groups[key] for key in sorted(groups)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pairs', type=Path)
    args = parser.parse_args()
    try:
        rows = json.loads(args.pairs.read_text(encoding='utf-8'))
        # Controlled rewrites are stress cases, not identified authors or models.
        if isinstance(rows, dict) and 'pairs' in rows:
            rows = [dict(id=p['id'], author='fixture-' + p['lang'], scene='resume',
                         model='synthetic-' + p['regime'], human=p['human_gold'], generated=p['llm_counterfeit'])
                    for p in rows['pairs']]
        if not isinstance(rows, list):
            raise ValueError('expected a nonempty JSON array')
        result = paired_rules(rows)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))

"""Chinese prose measurements. Local observations are not a verdict about an author."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from statistics import fmean, pstdev

from .linter import _ANTITHESIS_RE, _LONG_PRE_MODIFIER_RE, mask_protected_spans

_NAMES = {
    'contrast': '对举与真实纠错', 'terminology': '用词变化与概念换名', 'sections': '分节密度与整齐度',
    'rhythm': '句长与分句起伏', 'modifier': '过长前置定语', 'colon': '冒号用途',
    'logic': '段落承接', 'parallel': '密集列举与连续同构', 'metaphor': '比喻贴切度',
}
# Existing findings are evidence references, never additional votes for the same issue.
_FAMILY = {
    'zh-unprompted-negation': 'contrast', 'zh-long-pre-modifier': 'modifier',
    'zh-anthropomorphic-metaphor': 'metaphor', 'zh-meta-colon-cue': 'colon',
    'zh-colon-label-opener': 'colon', 'zh-narrator-signpost': 'colon',
    'long-sentence-monotony': 'rhythm', 'personal-oov-jargon': 'terminology',
    'zh-essay-enum-scaffold': 'parallel', 'zh-three-step-pipeline': 'parallel',
    'zh-defensive-lead': 'stance', 'zh-edit-narration': 'stance',
    'zh-unearned-praise': 'stance', 'zh-service-tail': 'stance',
}
_LABELS = {
    'contrast': ('rhetorical', 'correction'), 'terminology': ('renamed', 'stable'),
    'colon': ('announcement', 'definition', 'quote', 'list', 'other'),
    'logic': ('linked', 'unsupported', 'shift'), 'parallel': ('template', 'intentional'),
    'modifier': ('overloaded', 'necessary'),
}
_HAN = re.compile('[一-鿿]')
_HEAD = re.compile(r'^(?:#{1,6}\s+|[一二三四五六七八九十]+、.{1,32}$|\d{2}\s+.{1,32}$|\*\*[^*]{1,40}\*\*$)')
_SKIP = re.compile(r'^(?:>|\||[-*+]\s|\d+[.)、]\s|!\[|(?:发件人|收件人|抄送|主题|电话|邮箱)[：:])')
_METAPHOR = re.compile(r'(?:如同|好比|犹如|宛如|仿佛|比作|就像|像(?:一|个|是))')
_COLON = re.compile(r'(?<!\d)[：:]|[：:](?!\d)')


def _cv(values):
    return round(pstdev(values) / fmean(values), 3) if len(values) >= 3 else None


def _diversity(tokens, window=50):
    """Linear moving type/token ratio and bidirectional MTLD over adjacent Han pairs."""
    if len(tokens) < window:
        return None, None
    counts = Counter(tokens[:window])
    total = len(counts)
    for i in range(window, len(tokens)):
        old = tokens[i - window]
        counts[old] -= 1
        if not counts[old]:
            del counts[old]
        counts[tokens[i]] += 1
        total += len(counts)
    mattr = total / (window * (len(tokens) - window + 1))

    def length(seq):
        seen = set()
        n = factors = 0
        for token in seq:
            seen.add(token)
            n += 1
            if len(seen) <= .72 * n:
                factors += 1
                n = 0
                seen.clear()
        if n:
            factors += (1 - len(seen) / n) / .28
        return len(tokens) / factors if factors else None

    fwd, rev = length(tokens), length(reversed(tokens))
    return round(mattr, 3), round((fwd + rev) / 2, 2) if fwd and rev else None


def measure(text: str, suggestions=(), judgments=None, disabled=()) -> dict:
    """One line-indexed candidate set shared by reports and semantic review."""
    fingerprint = hashlib.sha256(text.encode()).hexdigest()
    if judgments is None:
        judgments = {'sha256': fingerprint, 'labels': {}}
    if not isinstance(judgments, dict) or judgments.get('sha256') != fingerprint or not isinstance(judgments.get('labels'), dict):
        raise ValueError('Judgments must match the exact draft SHA-256 and contain a labels object')
    labels = judgments['labels']
    locations = {name: set() for name in _NAMES}
    groups = {name: [] for name in _NAMES}
    references = {}
    for i, finding in enumerate(suggestions):
        family = _FAMILY.get(finding['rule_id'], 'scene' if finding['rule_id'].startswith(('sms-', 'speech-', 'l1-')) else 'expression')
        references.setdefault(family, []).append(i)
    suppressed = {_FAMILY.get(k) for k in disabled if k in ('zh-unprompted-negation', 'zh-long-pre-modifier', 'zh-anthropomorphic-metaphor')}

    def candidate(kind, start, end, position=0):
        if kind in suppressed:
            return
        locations[kind].add(end)
        key = f'{kind}:{start}-{end}:{position}'
        value = labels.get(key)
        if key in labels and (kind not in _LABELS or value not in (*_LABELS[kind], 'uncertain')):
            raise ValueError('Invalid semantic label: ' + key)
        groups[kind].append((key, value))

    tokens, sentences, clauses, section_sizes, per_section = [], [], [], [], []
    han = headings = section = section_sents = dense = 0
    prev_end = first = last = 0
    frames = []
    paragraph_sentences = 0
    multi_clause = False
    joins = []

    def finish_paragraph():
        nonlocal first, paragraph_sentences, prev_end, multi_clause
        if not first:
            return
        if paragraph_sentences > 1 or first != last or multi_clause:
            candidate('terminology', first, last)
        if prev_end:
            candidate('logic', prev_end, first)
            joins.append(groups['logic'][-1][1])
        prev_end, first, paragraph_sentences = last, 0, 0
        multi_clause = False
        frames.clear()

    fence = ''
    masked = mask_protected_spans(text)
    for n, (raw, clean) in enumerate(zip(text.splitlines(), masked.splitlines()), 1):
        line = clean.strip()
        if fence:
            if raw.strip().startswith(fence) and not raw.strip().strip(fence[0]):
                fence = ''
            continue
        if n == 1 and raw.strip() == '---':
            fence = '---'
        elif opening := re.match(r'^ {0,3}(`{3,}|~{3,})', raw):
            fence = opening[1]
        if fence or not line or _HEAD.match(line) or _SKIP.match(line) or not _HAN.search(line):
            finish_paragraph()
            if raw.strip():
                prev_end = 0
                joins.append(None)
            if _HEAD.match(line):
                headings += 1
                locations['sections'].add(n)
                if section:
                    section_sizes.append(section)
                    per_section.append(section_sents)
                section = section_sents = 0
            continue
        first = first or n
        last = n
        size = len(_HAN.findall(line))
        han += size
        section += size
        for run in re.findall('[一-鿿]{2,}', line):
            tokens.extend(run[j:j + 2] for j in range(len(run) - 1))
        for kind, rx in (('contrast', _ANTITHESIS_RE), ('modifier', _LONG_PRE_MODIFIER_RE), ('colon', _COLON), ('metaphor', _METAPHOR)):
            for match in rx.finditer(clean):
                candidate(kind, n, n, match.start() + 1)
        multi_clause |= '，' in line
        for match in re.finditer(r'[^。！？；]+[。！？；]?', clean):
            sentence = match[0].strip()
            length = len(_HAN.findall(sentence))
            if not length:
                continue
            sentences.append(length)
            section_sents += 1
            paragraph_sentences += 1
            for part in re.finditer(r'[^，,：:。！？；]+', match[0]):
                clause = part[0]
                chars = len(_HAN.findall(clause))
                if chars:
                    clauses.append(chars)
                if clause.count('、') >= 2:
                    candidate('parallel', n, n, match.start() + part.start() + 1)
                    dense += 1
            frames.append((n, length, sentence.count('，'), sentence[-1]))
            if len(frames) > 3:
                frames.pop(0)
            if len(frames) == 3 and len({x[2:] for x in frames}) == 1 and max(x[1] for x in frames) <= 2 * min(x[1] for x in frames):
                candidate('parallel', frames[0][0], n, -(match.start() + 1))
    finish_paragraph()
    if section:
        section_sizes.append(section)
        per_section.append(section_sents)
    if set(labels).difference(key for items in groups.values() for key, _ in items):
        raise ValueError('Judgment references an unknown candidate')
    longest = streak = 0
    for value in joins:
        streak = streak + 1 if value == 'linked' else 0
        longest = max(longest, streak)
    mattr, mtld = _diversity(tokens)
    metrics = {}
    for kind, name in _NAMES.items():
        items = groups[kind]
        row = {'name': name, 'lines': sorted(locations[kind])}
        if kind not in ('sections', 'rhythm'):
            row.update(candidates=len(items))
            if kind not in ('terminology', 'logic'):
                row['per_1k'] = round(len(items) * 1000 / han, 3) if han >= 200 else None
        if items and kind in _LABELS:
            row.update(ids=[k for k, _ in items], labels=dict(Counter(v for _, v in items if v)),
                       pending=sum(v is None for _, v in items), choices=[*_LABELS[kind], 'uncertain'])
            decided = len(items) - row['pending'] - row['labels'].get('uncertain', 0)
            positive = _LABELS[kind][0]
            row['share_label'] = positive
            row['confirmed_share'] = round(row['labels'].get(positive, 0) / decided, 3) if decided else None
        metrics[kind] = row
    metrics['terminology'].update(mattr50=mattr, mtld=mtld, bigrams=len(tokens))
    metrics['sections'].update(headings=headings, per_1k=round(headings * 1000 / han, 3) if han >= 200 else None,
                               length_cv=_cv(section_sizes), sentences_per_section=round(fmean(per_section), 2) if headings and per_section else None)
    metrics['rhythm'].update(sentences=len(sentences), sentence_cv=_cv(sentences), clause_cv=_cv(clauses),
                            sentence_sd=round(pstdev(sentences), 2) if len(sentences) >= 3 else None)
    metrics['logic']['longest_confirmed_chain'] = longest if any(v and v != 'uncertain' for v in joins) else None
    metrics['parallel'].update(dense_lists=dense, triples=len(groups['parallel']) - dense)
    metrics['metaphor']['action'] = 'author'
    return {'sha256': fingerprint, 'prose_hanzi': han, 'metrics': metrics, 'suggestion_indices': references}


def attach_indicators(payload: dict, text: str, profile: dict, cfg, before, judgments) -> None:
    """Keep the existing findings stable; each reference indexes a finding, not another alert."""
    disabled = cfg['disabled_rules'] if cfg else ()
    report = measure(text, payload['suggestions'], judgments, disabled)
    payload['indicators'] = report
    metrics = report['metrics']
    payload['review_locations'] = {k: m['lines'] for k, m in metrics.items() if m['lines']}
    author = cfg['profile'] if cfg and cfg['register'] == payload['register'] else {}
    report['context'] = {
        'scene': payload['scene'], 'author_baseline': author,
        'draft_profile': {key: profile[key] for key in author},
        'personal_lexicon': payload['lexicon_active'], 'must_fix': len(payload['must_fix']),
        'fact_ok': payload['fact_gate']['ok'] if payload['fact_gate'] else None,
        'claims_to_check': len(payload['taste']['unanchored_claims']),
    }
    if before is not None:
        prior = measure(before, disabled=disabled)['metrics'] if before != text else metrics
        report['changes'] = {k: {field: [prior[k][field], value] for field, value in m.items()
                                 if field in prior[k] and (value is None or isinstance(value, (int, float))) and value != prior[k][field]
                                 and field not in ('pending', 'confirmed_share', 'longest_confirmed_chain')}
                             for k, m in metrics.items()}
        report['changes'] = {k: v for k, v in report['changes'].items() if v}


def format_indicators(report: dict) -> str:
    lines = [f"正文 {report['prose_hanzi']} 汉字。候选不是错误；— 表示样本不足或尚未判读。"]
    keys = {'candidates': '候选', 'mattr50': '滑窗多样性', 'mtld': '多样性长度', 'headings': '标题',
            'per_1k': '每千字', 'length_cv': '节长变异系数', 'sentence_cv': '句长变异系数',
            'clause_cv': '分句变异系数', 'longest_confirmed_chain': '已确认最长承接',
            'dense_lists': '列举', 'triples': '三连', 'pending': '待复核'}
    for kind, row in report['metrics'].items():
        details = [f"{title} {row[k] if row[k] is not None else '—'}" for k, title in keys.items() if k in row]
        if row.get('labels'):
            details.append(str(row['labels']))
        if row['lines']:
            details.append('行 ' + ','.join(map(str, row['lines'][:6])) + ('…' if len(row['lines']) > 6 else ''))
        if kind == 'metaphor':
            details.append('仅供作者判断')
        lines.append(row['name'] + '：' + '，'.join(details))
    context = report['context']
    lines.append(f"场景 {context['scene']}，必改 {context['must_fix']}，待核实主张 {context['claims_to_check']}，个人词表{'已启用' if context['personal_lexicon'] else '未启用'}")
    if context['author_baseline']:
        lines.append(f"同场景作者基线：{context['author_baseline']}；本稿：{context['draft_profile']}")
    for kind, diff in report.get('changes', {}).items():
        fields = [f"{keys.get(k, k)} {a if a is not None else '—'} → {b if b is not None else '—'}" for k, (a, b) in diff.items()]
        lines.append(report['metrics'][kind]['name'] + '变化：' + '，'.join(fields))
    return '\n'.join(lines)

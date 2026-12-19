"""Deterministic dual-track prose linter and post-edit fact verifier (stdlib-only)."""

from __future__ import annotations

import json
import re
import tomllib
from collections import Counter
from pathlib import Path
from typing import Iterable

from .stylometry import effective_sentence_units, profile_texts, split_sentences

DEFAULT_BUZZWORDS = (
    "抓手",
    "赋能",
    "闭环",
    "底座",
    "心智",
    "组合拳",
    "跃迁",
    "破局",
    "矩阵",
    "势能",
)

# Universal candidate catalog of Chinese LLM "mannered prose" & insider-cosplay idioms.
# Never applied blindly: only terms with 0 hits in a user's own compiled corpus (lexicon.json)
# trigger `personal-oov-jargon`, so every author keeps the terms they genuinely use.
DEFAULT_MANNERED_JARGON = (
    "薄核",
    "薄壳",
    "收口",
    "暗涨",
    "时代局限",
    "战略取舍",
    "最难啃",
    "啃骨头",
    "抓手",
    "赋能",
    "闭环",
    "底座",
    "心智",
    "组合拳",
    "跃迁",
    "破局",
    "矩阵",
    "势能",
    "颗粒度",
    "方法论",
    "全链路",
    "多维度",
    "深水区",
    "兜底",
    "下沉",
    "沉淀",
    "打通",
    "拉通",
    "护航",
    "筑牢",
    "彰显",
    "底层逻辑",
    "顶层设计",
    "商业闭环",
    "价值闭环",
    "能力沉淀",
    "认知跃迁",
    "认知增量",
    "价值释放",
    "打开想象空间",
    "结构性机会",
    "关键命题",
    "深层逻辑",
    "技术底座",
    "核心变量",
    "迭代闭环",
    "微光",
    "丰盈",
    "滚烫",
    "安放",
    "抵达",
    "重塑",
    "范式转移",
    "核心引擎",
    "不可或缺",
    "深度融合",
    "全面升级",
    "质的飞跃",
    "更稳的做法",
    "更稳妥的做法",
    "更优解",
    "管用",
    "红线",
    "差异评论",
    "API 契约",
    "接口契约",
    "交卷契约",
    "证据底稿",
    "一页结论",
    "人工确认卡点",
    "确认卡点",
    "审批卡点",
    "慢而随机",
    "赋能底座",
    "心智沉淀",
    "生态底座",
)

LAYER0_RULE_IDS = frozenset(
    {
        "zh-dangling-preposition-clause",
        "zh-subject-verb-mismatch",
        "zh-translationese-calque",
        "zh-self-deprecating-disclaimer",
        "en-ai-antithesis",
        "en-ste-hollow-verb",
    }
)

# A style match alone is not evidence that changing the sentence helps.
REPAIR_RULES = frozenset({
    "zh-dangling-preposition-clause", "zh-subject-verb-mismatch", "zh-translationese-calque",
})


def review_findings(result: dict) -> tuple[list[dict], list[dict]]:
    required = list(result["defects"])
    advisory = []
    colon_lines = {}
    for item in result["suggestions"]:
        rule = item["rule_id"]
        if rule in REPAIR_RULES:
            required.append({**item, "tier": "defect"})
            continue
        if rule in {"l1-punctuation-drift", "long-sentence-monotony"}:
            action = "observe"
        elif rule == "zh-anthropomorphic-metaphor":
            action = "author"
        else:
            action = "review"
        if rule in {'zh-meta-colon-cue', 'zh-narrator-signpost', 'zh-colon-label-opener'}:
            # Only merge the same opening label, not another colon later in the sentence.
            quote = item['quote'].strip()
            if quote.count('：') + quote.count(':') == 1:
                key = (item['line'], quote)
                if key in colon_lines:
                    advisory[colon_lines[key]].setdefault('related_rules', []).append(rule)
                    continue
                colon_lines[key] = len(advisory)
        advisory.append({**item, "action": action})
    return required, advisory


REGISTER_L1_LIMITS = {
    "general": {"、": 3.5, "；": 1.0, "——": 0.5, "（）": 3.0},
    "notes": {"、": 3.5, "；": 0.5, "——": 0.5, "（）": 2.0},
    "email": {"、": 7.5, "；": 1.0, "——": 0.5, "（）": 5.0},
    "sms": {"、": 1.5, "；": 0.0, "——": 0.0, "（）": 1.0},
    "speech": {"、": 2.5, "；": 0.5, "——": 0.5, "（）": 1.0},
}
DEFAULT_L1_LIMITS = REGISTER_L1_LIMITS["general"]
# Minimum raw occurrence counts before firing rate-based punctuation drift (prevents
# small-sample Poisson noise such as 1-3 normal marks in a 250-char note tripping /1k caps).
# Ignored when a register's cap is 0.0 (e.g., sms banning ';' or '——' outright).
L1_MIN_RAW_COUNTS = {"、": 4, "；": 2, "——": 2, "（）": 3}

_FENCED_CODE_RE = re.compile(r"(?m)^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?^ {0,3}\1[ \t]*$")
_INLINE_CODE_RE = re.compile(r"(?<!`)(`+)([^`\n]+?)\1(?!`)")
_URL_RE = re.compile(r"https?://[^\s<>\"'()（）\[\]【】，。；！？、：”’」』]+")
_HTML_TAG_RE = re.compile(r"<[A-Za-z/!][^>\n]*>")
_QUOTED_SPECIMEN_RE = re.compile(r"(?:“[^”\n]{1,60}”|「[^」\n]{1,60}」|『[^』\n]{1,60}』|\"[^\"\n]{1,60}\")")

# Track A deterministic defect regexes
_PLACEHOLDER_RE = re.compile(r"\[(?:TODO[^\]]*|公司名称|insert[^\]]*|\.\.\.)\]", re.IGNORECASE)
_CHATBOT_WRAPPER_RE = re.compile(
    r"(?:当然可以！|希望以上内容对您有所帮助|如果您需要进一步调整|I hope this helps|Great question!)",
    re.IGNORECASE,
)
_OAICITE_RE = re.compile(r"\[oaicite:\d+\]")

# Track B deterministic structural slop regexes
_NOUN_STACK_SLOGAN_RE = re.compile(
    r"(?:包括|通过|基于)[^，。\n]{4,28}(?:校验|白名单|检查|机制)(?:阻断|保证|确保|保障|提升|打通)"
)
_ANTITHESIS_RE = re.compile(
    r"(?:(?:(?:并)?不是|并非|绝非|不(?:仅仅|仅|只|单)是)[^，。；！？\n]{1,28}[，,]?\s*而是"
    r"|没(?:有)?(?:上|用|选|采用|选择)[^，。；！？\n]{1,24}[，,]?\s*而是"
    r"|不在(?:于)?[^，。；！？\n]{1,28}[，,]?\s*而在(?:于)?"
    r"|与其说[^，。；！？\n]{1,24}[，,]?\s*(?:倒)?不如说?"
    r"|看似[^，。；！？\n]{1,20}[，,]\s*实则"
    r"|表面上[^，。；！？\n]{1,20}[，,]\s*(?:实则|实际上)"
    r"|[。！？]\s*而是)"
)
_NARRATOR_SIGNPOST_RE = re.compile(
    r"(?:(?:核心|重点|主要|一共)做了(?:两|三|四)件事[：:]"
    r"|(?:难点|痛点|挑战)会?(?:集中|转)到(?:两|三|四)个[^，。：\n]{0,8}[：:]"
    r"|(?:不过|但|但是)?(?:缺点|坏处|优点|好处)也很明显[，,：:])"
)
_META_COLON_CUE_RE = re.compile(
    r"(?:(?:一句话(?:总结|说|概括)|简单说|说白了|说穿了|先说结论|核心观点|核心在于|关键在于|本质在于|换句话说|也就是说|我的(?:观点|判断|结论))[：:]"
    r"|(?:^|(?<=[。！？\n]))\s*(?:说白了|说穿了|先说结论)[，,])"
)
_LIGHT_VERB_PADDING_RE = re.compile(
    r"(?:(?:进行了|进行一次|进行一场|作出|做出|给予|予以)了?[^，。！？\n]{0,6}(?:调整|优化|升级|分析|讨论|沟通|梳理|复盘|迭代|探索|规划|说明|处理|评估|决定)"
    r"|完成了?对[^，。！？\n]{1,16}的"
    r"|起到了?[^，。！？\n]{1,12}的作用)"
)
# Candidate only: a concrete limit on the evidence may be the point of the reply.
_DEFENSIVE_LEAD_RE = re.compile(
    r"(?:^|(?<=[。！？]))\s*(?:(?:(?:需要|有必要|我得|我想)?先|需要(?:特别|谨慎)?)(?:说明|声明|澄清|强调)(?:一下|一点|的是)?[，：,:。]"
    r"|为(?:了)?(?:避)?免(?:(?:误解|误会|歧义)[，,]|[^，,。；！？]{1,32}[，,]\s*(?:需要|有必要|先|特此)(?:特别|先)?(?:说明|声明|澄清|强调))"
    r"|(?:请注意[，,])?我(?:不能|无法|没法)(?:保证|承诺|替你|给出)[^。！？]{1,45}[，；：。]\s*\S"
    r"|(?:请不要把|不能仅凭)[^。！？]{1,42}(?:当[成作]|也不能|也无法)[^。！？]{1,36}[；：，。]\s*\S)"
)
_EDITORIAL_CUES = (
    ('zh-service-tail', re.compile(r'(?:如果|要是|如)(?:你|您)?(?:愿意|需要|有需要)[，,]?我(?:还|也|还可)?(?:可以|能)[^。！？]{2,80}[。！？]?$'),
     'Is this extra offer part of the request? Keep actual commitments and agreed next steps.'),
    ('zh-unearned-praise', re.compile(r'^(?:你|您|非常感谢|这个问题)[^。！？]{0,40}(?:特别|非常|非常值得|很有|相当)(?:值得肯定|认可|重要|有价值|细致|到位|好问题|有道理)'),
     'Check whether praise adds information. Preserve genuine thanks and the author’s specific feedback.'),
    ('zh-edit-narration', re.compile(r'(?:之所以(?:先|特意|单独)?(?:写|说明)|我(?:特意|把[^，。]{1,12}分开)(?:写|先说明)|这样写[，,])'),
     'Does this explain the writing process instead of the subject? Keep necessary explanations of the method.'),
)
_ANTHROPOMORPHIC_METAPHOR_RE = re.compile(
    r"(?:像|如同|好比|犹如|相当于)[^，。！？\n]{0,6}一[位名个][^，。！？\n]{0,14}"
    r"(?:导师|秘书|助手|顾问|管家|审查员|实习生|军师|教练|伙伴|专家|舵手|灯塔)"
)
_ERA_OR_RALLY_CLICHE_RE = re.compile(
    r"(?:^|(?<=[。！？\n]))\s*(?:在当今[^，。！？\n]{0,16}(?:时代|社会|世界)"
    r"|在这个[^，。！？\n]{0,16}的(?:时代|年代)"
    r"|(?:[^，。！？\n]{1,6}，)?让我们[^。！？\n]{0,30}吧)"
)
_ESSAY_ENUM_SCAFFOLD_RE = re.compile(
    r"(?:^|[。！？；\n])\s*首先[，,][\s\S]{6,500}(?:^|[。！？；\n])\s*(?:其次|再次)[，,][\s\S]{6,500}(?:^|[。！？；\n])\s*最后[，,]"
)
_TRANSLATIONESE_SHELL_RE = re.compile(
    r"(?:受到[^，。！？\n]{1,12}的(?:关注|重视|挑战)|以一种[^，。！？\n]{2,12}的(?:方式|形式))"
)
# Layer 0 (80% ASD-STE100 + Chinese Anti-Grammar-Defect / Anti-Calque + Bilingual De-Slop)
_ZH_DANGLING_PREPOSITION_RE = re.compile(
    r"(?:针对(?![^，,。；\n]{1,52}(?:问题|痛点|瓶颈|情况|场景|现象|缺陷|隐患|风险|难题|短板|需求|挑战|限制|差异))[A-Za-z0-9\u4e00-\u9fff +/_.-]{4,46}(?:易错|较慢|缓慢|慢而随机|不稳定|偏高|偏低|过高|过低|困难|繁琐|严重|滞后|混乱|冗长|低效|耗时(?:长|久)?|不一致|不兼容|不可控|难维护)[，,]"
    r"|针对(?![^，,。；\n]{1,52}(?:问题|痛点|瓶颈|情况|场景|现象|缺陷|隐患|风险|难题|短板|需求|挑战|限制|差异))[^，,。；\n]{2,20}(?:缺|缺乏|缺少)[^，,。；\n]{2,22}[，,]"
    r"|(?:针对|排查出|定位出)(?![^，,。；\n]{2,56}(?:问题|痛点|原因|根因|缺陷|隐患|瓶颈|情况|现象|漏洞|故障|风险|难题|场景))[^，,。；\n]{4,40}(?:导致|引发|造成)[^，,。；\n]{2,20}[，,])"
)
_ZH_SUBJECT_VERB_MISMATCH_RE = re.compile(
    r"(?:(?:提案|假说|草案|提议|方案文档|设计文档|调研报告)(?:已|已经|在生产环境|在线上)?(?:试运行|上线运行|稳定运行|平稳运行|投入运行|并网运行)"
    r"|(?:拦截|阻断|屏蔽|过滤)[^，。；\n]{1,18}(?:与|和|及)(?:丢|漏|缺|少)(?:数字|链接|参数|字段|上下文))"
)
_ZH_TRANSLATIONESE_CALQUE_RE = re.compile(
    r"(?:差异评论|API\s*契约|接口契约|交卷契约|证据底稿|一页结论|(?:人工)?确认卡点|审批卡点|慢而随机|赋能底座|心智沉淀|生态底座)"
)
_ZH_SELF_DEPRECATING_DISCLAIMER_RE = re.compile(
    r"(?:^|\n)\s*(?:[*>-]+\s*)?(?:明确边界|先声明边界|能力边界声明|免责边界)[：:]\s*[^。\n]{0,36}(?:判断不了|解决不了|无法判断|不能替代|不负责)"
)
_EN_AI_ANTITHESIS_RE = re.compile(
    r"\b(?:[Ii]t(?:'s|\s+is)\s+not\s+just\s+[^.,;\n]{2,45}\s*(?:—|--|-|,)\s*it(?:'s|\s+is)\b"
    r"|[Nn]ot\s+only\s+does\s+it\b[^.\n]{4,60}\bbut\s+it\s+also\b"
    r"|[Ss]ay\s+goodbye\s+to\s+[A-Za-z])"
)
_EN_STE_HOLLOW_VERB_RE = re.compile(
    r"\b(?:delve[sd]?\s+into|in\s+today's\s+fast-paced|serves?\s+as\s+a\s+testament\s+to"
    r"|plays?\s+a\s+pivotal\s+role\s+in|unlock(?:s|ed|ing)?\s+the\s+full\s+potential\s+of"
    r"|perform(?:ed|s|ing)?\s+an?\s+(?:optimization|analysis|investigation|enhancement|assessment)\s+of"
    r"|conduct(?:ed|s|ing)?\s+an?\s+(?:optimization|investigation|enhancement)\s+of)\b",
    re.IGNORECASE,
)
_PR_SPIN_DRAWBACK_RE = re.compile(r"(?:(?:明确的|一定的)?时代局限|故意放弃了|战略性放弃|战略取舍)")
_PRO_CUE_RE = re.compile(r"(?:好处是|优点是)")
_CON_CUE_RE = re.compile(r"(?:坏处|缺点|劣势|代价|局限|不足|问题在于|问题是|撑不住|没做|风险)")
_THROAT_CLEARING_RE = re.compile(
    r"^(?:值得注意的是|需要指出的是|值得一提的是|毋庸置疑|众所周知|先坦诚说明"
    r"|不可否认|换言之|换句话说|与此同时|从某种意义上(?:说|讲)|更微妙的是)[，,、：:]"
)
_MORALIZING_CLOSER_RE = re.compile(r"^(?:展望未来|总而言之|综上所述|归根结底)[，,：:]")
_THREE_STEP_PIPELINE_RE = re.compile(r"先[^。！？\n]{4,}再[^。！？\n]{4,}(?:看|让|确保|从而)")
_LONG_PRE_MODIFIER_RE = re.compile(
    r"(?:(?:一个|一种|一套|一项)(?:能够|可以|用于|用来|面向|基于|具备|围绕)[^，。；！？\n()（）]{10,}的[\u4e00-\u9fff]{2,6}"
    r"|(?:(?![你我他它])[\u4e00-\u9fff]){2,5}的(?:(?![你我他它])[\u4e00-\u9fff]){2,5}的(?:(?![你我他它])[\u4e00-\u9fff]){2,5}的[\u4e00-\u9fff]{2,6}"
    r"|(?:通过|基于|围绕|面向|实现|用于)(?:(?![了过着])[\u4e00-\u9fff]){14,}的[\u4e00-\u9fff]{2,6}"
    r"|针对(?:(?![了过着])[\u4e00-\u9fff]){14,}的(?!(?:问题|痛点|瓶颈|情况|场景|现象|缺陷|隐患|风险|难题|原因|根因)(?:[，,。；]|$))[\u4e00-\u9fff]{2,6})"
)
_TOPIC_SHELL_RE = re.compile(
    r"(?:^|(?<=[。！？]))\s*(?:对于[^，。\n]{2,14}(?:来说|而言)|就[^，。\n]{2,12}而言|在[^，。\n]{2,12}方面)[，,]"
)
_COLON_LABEL_RE = re.compile(r"^([\u4e00-\u9fff]{2,6})：\s*\S+")
_ALLOWED_METADATA_LABELS = frozenset({"收件人", "主题", "发件人", "抄送", "手机", "电话", "邮箱", "微信", "地址"})
_SMS_FORMAL_WRAPPER_RE = re.compile(r"(?:您好[，,：:]|敬请|特此通知|顺颂商祺|此致敬礼|如蒙回复|盼复)")

# Fact-gate token extractors (numeric+unit, percentages, URLs, inline code)
_NUMERIC_TOKEN_RE = re.compile(
    r"(?<![0-9A-Za-z_])\d+(?:\.\d+)?\s*(?:%|ms|s|h|天|小时|分钟|秒|MB|GB|KB|QPS|PR|倍|次|人|篇|年|月|日|万|亿|k|K|M|x|X)?(?![0-9A-Za-z_])"
)


def _blank_keep_newlines(match: re.Match[str]) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def mask_quoted_specimens(text: str) -> str:
    """Replace quoted specimen spans (“...”, 「...」, 『...』, \"...\") with spaces while preserving line numbers."""
    return _QUOTED_SPECIMEN_RE.sub(_blank_keep_newlines, text)


def mask_protected_spans(text: str, *, mask_quotes: bool = True) -> str:
    """Replace code, URLs, HTML tags, and optional quoted spans with spaces while preserving line numbers."""
    masked = _FENCED_CODE_RE.sub(_blank_keep_newlines, text)
    masked = _INLINE_CODE_RE.sub(_blank_keep_newlines, masked)
    masked = _URL_RE.sub(_blank_keep_newlines, masked)
    masked = _HTML_TAG_RE.sub(_blank_keep_newlines, masked)
    if mask_quotes:
        masked = mask_quoted_specimens(masked)
    return masked


def _line_number_at(text: str, index: int) -> int:
    return text.count("\n", 0, max(0, index)) + 1


def _finding(tier: str, rule_id: str, line: int, quote: str, message: str) -> dict:
    return {
        "tier": tier,
        "rule_id": rule_id,
        "line": line,
        "quote": quote.strip()[:120],
        "message": message,
    }


def load_linter_config(config_path: Path) -> dict:
    """Load register, L1 thresholds, and rule overrides from a replica.toml file."""
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    meta = data.get("meta") or {}
    register = str(meta.get("register", "general"))
    if register not in REGISTER_L1_LIMITS:
        raise ValueError(f"Unknown register in {config_path}: {register!r}")

    raw_limits = data.get("l1_limits") or {}
    l1_limits = {str(k): float(v) for k, v in raw_limits.items()}

    linter_cfg = data.get("linter") or {}
    extra_banned = [str(x) for x in (linter_cfg.get("extra_banned") or []) if str(x)]
    disabled_rules = [str(x) for x in (linter_cfg.get("disabled_rules") or []) if str(x)]

    return {
        "register": register,
        'profile': {k: v for k, v in data.get('profile', {}).items() if k in ('sentence_len_median', 'clause_len_median', 'burstiness_b') and isinstance(v, (float, int))},
        "l1_limits": l1_limits,
        "extra_banned": extra_banned,
        "disabled_rules": disabled_rules,
    }


def load_privacy_config(privacy_path: Path) -> dict:
    """Load outbound privacy terms and regex patterns from privacy.toml."""
    data = tomllib.loads(privacy_path.read_text(encoding="utf-8"))
    outbound = data.get("outbound") or {}
    return {
        "blocked_terms": [str(x) for x in (outbound.get("blocked_terms") or []) if str(x)],
        "blocked_patterns": [str(x) for x in (outbound.get("blocked_patterns") or []) if str(x)],
        "allow_private_sections": bool(outbound.get("allow_private_sections", False)),
    }


def load_personal_lexicon(lexicon_path: Path) -> dict:
    """Load a locally compiled personal lexicon.json (zero raw text; aggregate term counts only)."""
    data = json.loads(lexicon_path.read_text(encoding="utf-8"))
    corpus_chars = int(data.get("corpus_non_ws_chars", 0))
    min_chars = int(data.get("min_corpus_chars", 5000))
    active = bool(data.get("active", corpus_chars >= min_chars))
    zero_hit = [str(x) for x in (data.get("zero_hit_terms") or []) if str(x)]
    raw_counts = data.get("term_counts") or {}
    term_counts = {str(k): int(v) for k, v in raw_counts.items() if str(k)}
    return {
        "active": active,
        "corpus_non_ws_chars": corpus_chars,
        "min_corpus_chars": min_chars,
        "zero_hit_terms": zero_hit if active else [],
        "term_counts": term_counts if active else {},
    }


def check_privacy(
    text: str,
    *,
    blocked_terms: Iterable[str] | None = None,
    blocked_patterns: Iterable[str] | None = None,
) -> list[dict]:
    """Scan outbound text for blocked private terms or regex patterns (Track A defects)."""
    findings: list[dict] = []
    for term in blocked_terms or ():
        t = term.strip()
        if not t:
            continue
        flags = re.IGNORECASE if t.isascii() else 0
        m = re.search(re.escape(t), text, flags=flags)
        if m:
            findings.append(
                _finding(
                    "defect",
                    "privacy-leak",
                    _line_number_at(text, m.start()),
                    "[REDACTED:term]",
                    "Blocked private term detected by outbound privacy gate.",
                )
            )
    for pat in blocked_patterns or ():
        p = pat.strip()
        if not p:
            continue
        m = re.search(p, text)
        if m:
            findings.append(
                _finding(
                    "defect",
                    "privacy-leak",
                    _line_number_at(text, m.start()),
                    "[REDACTED:pattern]",
                    "Matched blocked outbound privacy pattern.",
                )
            )
    return findings


def lint_text(
    text: str,
    *,
    plain_text: bool = False,
    register: str = "general",
    extra_banned: Iterable[str] | None = None,
    l1_limits: dict[str, float] | None = None,
    disabled_rules: Iterable[str] | None = None,
    privacy_terms: Iterable[str] | None = None,
    privacy_patterns: Iterable[str] | None = None,
    personal_zero_hit_terms: Iterable[str] | None = None,
) -> dict:
    """Run Stage-2 Track A (Defect) and Track B (Suggestion) checks on prose."""
    if register not in REGISTER_L1_LIMITS:
        raise ValueError(f"Unknown register {register!r}; expected one of {tuple(REGISTER_L1_LIMITS)}")
    defects: list[dict] = []
    suggestions: list[dict] = []

    code_url_masked = mask_protected_spans(text, mask_quotes=False)
    full_masked = mask_protected_spans(text, mask_quotes=True)

    # --- Track A: Objective Defects ---
    for m in _PLACEHOLDER_RE.finditer(code_url_masked):
        defects.append(_finding("defect", "unfilled-placeholder", _line_number_at(text, m.start()), m.group(0), "Replace or remove unfilled bracket placeholder."))

    for m in _OAICITE_RE.finditer(text):
        defects.append(_finding("defect", "chatbot-citation-leak", _line_number_at(text, m.start()), m.group(0), "Remove leaked internal citation tag."))

    for m in _CHATBOT_WRAPPER_RE.finditer(text):
        defects.append(_finding("defect", "chatbot-wrapper", _line_number_at(text, m.start()), m.group(0), "Delete leftover AI assistant greeting or closing wrapper."))

    if privacy_terms or privacy_patterns:
        defects.extend(
            check_privacy(
                text,
                blocked_terms=privacy_terms,
                blocked_patterns=privacy_patterns,
            )
        )

    if extra_banned:
        for term in extra_banned:
            if not term:
                continue
            idx = text.find(term)
            if idx != -1:
                defects.append(_finding("defect", "forbidden-term", _line_number_at(text, idx), term, f"Blocked restricted term: {term}"))

    if plain_text:
        for lineno, raw_line in enumerate(text.splitlines(), 1):
            if "**" in raw_line:
                defects.append(_finding("defect", "plain-markdown-bold", lineno, raw_line, "Plain-text email/message must not contain '**' bold markers."))
            if "`" in raw_line:
                defects.append(_finding("defect", "plain-markdown-backtick", lineno, raw_line, "Plain-text email/message must not contain backtick markers."))
            if re.match(r"^#{1,6}\s+", raw_line):
                defects.append(_finding("defect", "plain-markdown-heading", lineno, raw_line, "Plain-text email/message must not contain Markdown '#' headings."))
            if re.match(r"^>\s+", raw_line):
                defects.append(_finding("defect", "plain-markdown-quote", lineno, raw_line, "Remove leading '> ' quote marker from plain text."))

    # --- Track B: Stylistic & Structural Suggestions (scanned on quote/code-masked text) ---
    for lineno, (raw_line, m_line) in enumerate(zip(text.splitlines(), full_masked.splitlines()), 1):
        stripped_m = m_line.strip()
        if not stripped_m:
            continue
        if _NOUN_STACK_SLOGAN_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-noun-stack-slogan", lineno, raw_line, "Unpack compressed noun stack + slogan verb into 'how it fails -> how code stops it'.")
            )
        for rule, pattern, question in _EDITORIAL_CUES:
            if match := pattern.search(stripped_m):
                suggestions.append(_finding('suggestion', rule, lineno, match.group(), question))
        if _DEFENSIVE_LEAD_RE.search(stripped_m):
            suggestions.append(_finding(
                "suggestion", "zh-defensive-lead", lineno, raw_line,
                "Check whether the opening merely repeats a limitation. Lead with the result if clearer; preserve scope, uncertainty and any real warning.",
            ))
        if _ANTITHESIS_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-unprompted-negation", lineno, raw_line, "Keep genuine corrections and exclusions. Remove only a rhetorical contrast with no information loss.")
            )
        if _NARRATOR_SIGNPOST_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-narrator-signpost", lineno, raw_line, "Cut narrator signposting ('核心做了两件事：' / '缺点也很明显') and state the fact directly.")
            )
        if _PR_SPIN_DRAWBACK_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-fake-tradeoff", lineno, raw_line, "Replace PR-spin drawback framing ('时代局限/故意放弃/战略取舍') with a plain, unvarnished limitation.")
            )
        if _META_COLON_CUE_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-meta-colon-cue", lineno, raw_line, "Drop meta-announcement cue ('一句话总结：/先说结论：/说白了，') and state the conclusion directly.")
            )
        if _LIGHT_VERB_PADDING_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-light-verb-padding", lineno, raw_line, "Replace padded light-verb nominalization ('进行了优化/予以处理/起到了作用') with the direct action verb.")
            )
        if _ANTHROPOMORPHIC_METAPHOR_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-anthropomorphic-metaphor", lineno, raw_line, "Keep the metaphor unless the author requests a literal description.")
            )
        if _ERA_OR_RALLY_CLICHE_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-era-or-rally-cliche", lineno, raw_line, "Cut generic era opener ('在当今…时代') or rallying closer ('让我们…吧').")
            )
        if _TRANSLATIONESE_SHELL_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "zh-translationese-shell", lineno, raw_line, "Unpack English translationese shell ('以一种…的方式' / '受到…的关注') into direct Chinese.")
            )
        if _ZH_DANGLING_PREPOSITION_RE.search(stripped_m):
            suggestions.append(
                _finding(
                    "suggestion",
                    "zh-dangling-preposition-clause",
                    lineno,
                    raw_line,
                    "Layer 0 grammar: close '针对… / 排查出…导致…' with an explicit noun head ('…的问题 / …的原因') before the comma.",
                )
            )
        if _ZH_SUBJECT_VERB_MISMATCH_RE.search(stripped_m):
            suggestions.append(
                _finding(
                    "suggestion",
                    "zh-subject-verb-mismatch",
                    lineno,
                    raw_line,
                    "Layer 0 grammar: fix subject-verb or parallel-object mismatch (a document/proposal cannot '试运行'; keep coordinate objects grammatically symmetric).",
                )
            )
        m_calque = _ZH_TRANSLATIONESE_CALQUE_RE.search(stripped_m)
        if m_calque:
            suggestions.append(
                _finding(
                    "suggestion",
                    "zh-translationese-calque",
                    lineno,
                    m_calque.group(0),
                    f"Layer 0 anti-calque: replace machine-translated jargon '{m_calque.group(0)}' with idiomatic Chinese engineering phrasing and closed action-effect.",
                )
            )
        if _ZH_SELF_DEPRECATING_DISCLAIMER_RE.search(stripped_m):
            suggestions.append(
                _finding(
                    "suggestion",
                    "zh-self-deprecating-disclaimer",
                    lineno,
                    raw_line,
                    "Layer 0 framing: drop self-deprecating '明确边界：判断不了…' disclaimer; state concrete capabilities and scope directly.",
                )
            )
        if _EN_AI_ANTITHESIS_RE.search(stripped_m):
            suggestions.append(
                _finding(
                    "suggestion",
                    "en-ai-antithesis",
                    lineno,
                    raw_line,
                    "Layer 0 / kill-ai-slop: replace 'It's not just X — it's Y' or 'Say goodbye to X' copywriting cliché with a direct factual statement.",
                )
            )
        if _EN_STE_HOLLOW_VERB_RE.search(stripped_m):
            suggestions.append(
                _finding(
                    "suggestion",
                    "en-ste-hollow-verb",
                    lineno,
                    raw_line,
                    "Layer 0 (80% ASD-STE100): replace hollow light-verb nominalization or AI filler ('performed an optimization of', 'delve into') with a concrete active verb.",
                )
            )
        if register == "sms" and _SMS_FORMAL_WRAPPER_RE.search(stripped_m):
            suggestions.append(
                _finding("suggestion", "sms-formal-wrapper", lineno, raw_line, "Drop formal letter wrapper ('您好/顺颂商祺/盼复') in SMS/IM replies.")
            )
        m_colon = _COLON_LABEL_RE.match(stripped_m)
        if m_colon and m_colon.group(1) not in _ALLOWED_METADATA_LABELS:
            suggestions.append(
                _finding("suggestion", "zh-colon-label-opener", lineno, raw_line, "Keep fields, definitions and quotations. Fold an empty label into the sentence only if clearer.")
            )
        for seg in re.split(r"[。！？\n]+", m_line):
            seg_compact = re.sub(r"\s{2,}", " ", seg).strip()
            if not seg_compact:
                continue
            if _THROAT_CLEARING_RE.match(seg_compact):
                suggestions.append(
                    _finding("suggestion", "zh-throat-clearing", lineno, seg_compact, "Remove filler transition opener and state the point directly.")
                )
            if _MORALIZING_CLOSER_RE.match(seg_compact):
                suggestions.append(
                    _finding("suggestion", "zh-moralizing-closer", lineno, seg_compact, "Remove essay/poster moralizing closer.")
                )
            seg_nws = len(re.sub(r"\s+", "", seg_compact))
            if seg_nws >= 40 and _THREE_STEP_PIPELINE_RE.search(seg_compact):
                suggestions.append(
                    _finding("suggestion", "zh-three-step-pipeline", lineno, seg_compact, "Break single-sentence '先…再…看/让…' 3-step pipeline into short causal sentences.")
                )
            if _LONG_PRE_MODIFIER_RE.search(seg_compact):
                suggestions.append(
                    _finding("suggestion", "zh-long-pre-modifier", lineno, seg_compact, "Split >15-char pre-nominal modifier or nested '的…的…' chain into short clauses.")
                )
            if _TOPIC_SHELL_RE.search(seg_compact):
                suggestions.append(
                    _finding("suggestion", "zh-topic-shell-opener", lineno, seg_compact, "Drop translationese topic shell ('对于…来说/而言', '在…方面') and state the subject directly.")
                )
            if register == "speech":
                for sub_sent in split_sentences(seg_compact, min_non_ws=1):
                    for clause in re.split(r"[，；,;]+", sub_sent):
                        clause_units = effective_sentence_units(clause)
                        if clause_units > 28.0:
                            suggestions.append(
                                _finding("suggestion", "speech-long-breath", lineno, clause.strip(), f"Spoken clause has {clause_units:.1f} units (>28); split for easier breath cadence.")
                            )

    # Paragraph-level buzzword co-occurrence, unpaired pros, and personal zero-hit jargon
    zero_hit_set = [w.strip() for w in (personal_zero_hit_terms or ()) if w and w.strip()]
    offset = 0
    for para in re.split(r"(\n\s*\n)", full_masked):
        if para.strip() and not re.fullmatch(r"\n\s*\n", para):
            p_line = _line_number_at(full_masked, offset)
            hits = [w for w in DEFAULT_BUZZWORDS if w in para]
            if len(hits) >= 3:
                suggestions.append(
                    _finding(
                        "suggestion",
                        "zh-buzzword-cluster",
                        p_line,
                        text[offset : offset + 120].replace("\n", " "),
                        f"Paragraph packs {len(hits)} AI buzzwords ({', '.join(hits)}); replace with concrete mechanisms.",
                    )
                )
            if _PRO_CUE_RE.search(para) and not _CON_CUE_RE.search(para):
                suggestions.append(
                    _finding(
                        "suggestion",
                        "zh-fake-tradeoff",
                        p_line,
                        text[offset : offset + 120].replace("\n", " "),
                        "Paragraph states '好处是/优点是' without an explicit concrete drawback; pair pros with a plain downside or drop the rubric frame.",
                    )
                )
            if zero_hit_set:
                oov_hits = [w for w in zero_hit_set if w in para]
                if oov_hits:
                    suggestions.append(
                        _finding(
                            "suggestion",
                            "personal-oov-jargon",
                            p_line,
                            ", ".join(oov_hits),
                            f"Foreign AI mannered jargon ({', '.join(oov_hits)}) has 0 hits in your personal corpus; swap for plain literal words you actually use.",
                        )
                    )
        offset += len(para)

    # Document-level essay enumeration scaffold (首先…其次/再次…最后…)
    m_enum = _ESSAY_ENUM_SCAFFOLD_RE.search(full_masked)
    if m_enum:
        start = full_masked.index("首先", m_enum.start(), m_enum.end())
        suggestions.append(
            _finding(
                "suggestion",
                "zh-essay-enum-scaffold",
                _line_number_at(full_masked, start),
                full_masked[start:m_enum.end()].replace("\n", " "),
                "Keep ordered steps. Only simplify a redundant rhetorical outline.",
            )
        )

    # L1 punctuation & 3+ long-sentence monotony checks
    prof = profile_texts([text])
    limits = dict(REGISTER_L1_LIMITS[register])
    if l1_limits:
        limits.update(l1_limits)

    if prof["non_ws_chars"] >= 200:
        pmap = prof["punctuation_per_1k"]
        raw_counts = {
            "、": text.count("、"),
            "；": text.count("；"),
            "——": text.count("——"),
            "（）": (text.count("（") + text.count("）")) // 2,
        }
        checks = [
            ("、", pmap["、"]),
            ("；", pmap["；"]),
            ("——", pmap["——"]),
            ("（）", round((pmap["（"] + pmap["）"]) / 2.0, 2)),
        ]
        for label, rate in checks:
            cap = limits.get(label)
            if cap is None or rate <= cap:
                continue
            min_raw = 1 if cap == 0.0 else L1_MIN_RAW_COUNTS.get(label, 1)
            if raw_counts[label] >= min_raw:
                suggestions.append(
                    _finding("suggestion", "l1-punctuation-drift", 1, f"{label}={rate}/1k", f"Punctuation '{label}' density {rate}/1k exceeds target limit {cap}/1k.")
                )

    # 3+ consecutive long sentences (> 75 CJK-equivalent units: ~75 zh chars or ~179 en non-ws chars)
    sents = split_sentences(code_url_masked, min_non_ws=4)
    consec = 0
    for s in sents:
        if effective_sentence_units(s) > 75.0:
            consec += 1
            if consec == 3:
                suggestions.append(
                    _finding(
                        "suggestion",
                        "long-sentence-monotony",
                        1,
                        s,
                        "Three consecutive sentences exceed 75 CJK-equivalent units (~75 zh chars / ~180 en non-ws chars); insert a crisp short verdict.",
                    )
                )
                break
        else:
            consec = 0

    disabled = set(disabled_rules or ())
    if disabled:
        suggestions = [item for item in suggestions if item["rule_id"] not in disabled]

    return {"defects": defects, "suggestions": suggestions, "profile": prof}


def _extract_fact_tokens(text: str) -> Counter[str]:
    tokens: Counter[str] = Counter()
    for url in _URL_RE.findall(text):
        tokens[f"url:{url.rstrip('.,;)')}"] += 1
    for m in _INLINE_CODE_RE.finditer(text):
        tokens[f"code:{m.group(2).strip()}"] += 1
    no_urls = _URL_RE.sub(" ", text)
    for m in _NUMERIC_TOKEN_RE.finditer(no_urls):
        norm = re.sub(r"\s+", "", m.group(0))
        # Ignore isolated 1-digit list markers like "1" unless attached to a unit/decimal
        if re.fullmatch(r"\d", norm):
            continue
        tokens[f"num:{norm}"] += 1
    return tokens


def detect_layer0_issues(text: str) -> list[dict]:
    """Return Layer-0 (80% ASD-STE100 + Chinese anti-grammar-defect/anti-calque) findings on masked prose."""
    masked = mask_protected_spans(text, mask_quotes=True)
    issues: list[dict] = []
    specs = (
        ("zh-dangling-preposition-clause", _ZH_DANGLING_PREPOSITION_RE),
        ("zh-subject-verb-mismatch", _ZH_SUBJECT_VERB_MISMATCH_RE),
        ("zh-translationese-calque", _ZH_TRANSLATIONESE_CALQUE_RE),
        ("zh-self-deprecating-disclaimer", _ZH_SELF_DEPRECATING_DISCLAIMER_RE),
        ("en-ai-antithesis", _EN_AI_ANTITHESIS_RE),
        ("en-ste-hollow-verb", _EN_STE_HOLLOW_VERB_RE),
    )
    for rule_id, pat in specs:
        for m in pat.finditer(masked):
            issues.append(
                {
                    "rule_id": rule_id,
                    "line": _line_number_at(text, m.start()),
                    "quote": m.group(0).strip()[:80],
                }
            )
    return issues


def verify_edit(before: str, after: str) -> dict:
    """Verify factual parity (numbers, URLs, inline code) and reject second-order slop or calque swaps."""
    b_tokens = _extract_fact_tokens(before)
    a_tokens = _extract_fact_tokens(after)

    dropped = sorted((b_tokens - a_tokens).elements())
    fabricated = sorted((a_tokens - b_tokens).elements())

    before_masked = mask_protected_spans(before, mask_quotes=True)
    after_masked = mask_protected_spans(after, mask_quotes=True)
    second_order_pats = (
        _ANTITHESIS_RE,
        _ZH_DANGLING_PREPOSITION_RE,
        _ZH_SUBJECT_VERB_MISMATCH_RE,
        _ZH_TRANSLATIONESE_CALQUE_RE,
        _EN_AI_ANTITHESIS_RE,
        _EN_STE_HOLLOW_VERB_RE,
    )
    b_slop: Counter[str] = Counter()
    a_slop: Counter[str] = Counter()
    for pat in second_order_pats:
        for m in pat.finditer(before_masked):
            b_slop[m.group(0).strip()] += 1
        for m in pat.finditer(after_masked):
            a_slop[m.group(0).strip()] += 1
    second_order_slop = sorted((a_slop - b_slop).elements())

    return {
        "ok": not (dropped or fabricated or second_order_slop),
        "dropped": dropped,
        "fabricated": fabricated,
        "second_order_slop": second_order_slop,
    }

"""Zero-dependency BYOK LLM runner with deterministic Stage-2 gate and surgical repair (stdlib-only)."""

from __future__ import annotations

import json
import os
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .linter import (
    check_privacy,
    lint_text,
    load_linter_config,
    load_personal_lexicon,
    load_privacy_config,
    review_findings,
    verify_edit,
)
from .indicators import measure
from .revision import GUIDANCE, apply_edits, numbered
from .media import get_output_scene_spec
from .packer import SCENE_TO_REGISTER, VALID_SCENES, pack_scene

VALID_PROVIDERS = ("auto", "openai", "anthropic")

_ENV_PROVIDER_DEFAULTS: tuple[tuple[str, str, str, str], ...] = (
    ("OPENAI_API_KEY", "openai", "https://api.openai.com/v1", "gpt-4o-mini"),
    ("DEEPSEEK_API_KEY", "openai", "https://api.deepseek.com/v1", "deepseek-chat"),
    ("OPENROUTER_API_KEY", "openai", "https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
    ("ANTHROPIC_API_KEY", "anthropic", "https://api.anthropic.com", "claude-sonnet-4-5"),
)


def _is_local_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1")


def load_llm_config(bundle_dir: Path | None) -> dict[str, Any]:
    """Load optional `.replica/llm.toml` without ever accepting plaintext API keys."""
    if bundle_dir is None:
        return {}
    cfg_path = bundle_dir / "llm.toml"
    if not cfg_path.is_file():
        return {}
    data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
    section = data.get("llm", data) if isinstance(data, dict) else {}
    if not isinstance(section, dict):
        return {}
    if section.get("api_key"):
        raise ValueError(
            f"Refusing plaintext 'api_key' in {cfg_path}; store the environment variable name in 'api_key_env' instead."
        )
    out: dict[str, Any] = {}
    for key in ("provider", "base_url", "model", "api_key_env"):
        val = section.get(key)
        if isinstance(val, str) and val.strip():
            out[key] = val.strip()
    if "temperature" in section:
        out["temperature"] = float(section["temperature"])
    if "max_tokens" in section:
        out["max_tokens"] = int(section["max_tokens"])
    if "timeout" in section:
        out["timeout"] = int(section["timeout"])
    return out


def resolve_byok_config(
    *,
    bundle_dir: Path | None = None,
    provider: str = "auto",
    base_url: str | None = None,
    model: str | None = None,
    api_key_env: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout: int | None = None,
    require_key: bool = True,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve BYOK endpoint configuration from CLI args, environment variables, and optional llm.toml."""
    env = os.environ if environ is None else environ
    file_cfg = load_llm_config(bundle_dir)

    raw_provider = (
        provider
        if provider and provider != "auto"
        else env.get("REPLICA_PROVIDER", "").strip()
        or file_cfg.get("provider", "auto")
    ).lower()
    if raw_provider not in VALID_PROVIDERS:
        raise ValueError(f"Unsupported provider {raw_provider!r}; expected one of {VALID_PROVIDERS}.")

    resolved_base = (
        (base_url or "").strip()
        or env.get("REPLICA_BASE_URL", "").strip()
        or file_cfg.get("base_url", "")
    )
    resolved_model = (
        (model or "").strip()
        or env.get("REPLICA_MODEL", "").strip()
        or file_cfg.get("model", "")
    )
    resolved_key_env = (
        (api_key_env or "").strip()
        or file_cfg.get("api_key_env", "")
    )

    api_key = ""
    key_source = ""
    if resolved_key_env:
        api_key = env.get(resolved_key_env, "").strip()
        key_source = resolved_key_env
    elif env.get("REPLICA_API_KEY", "").strip():
        api_key = env.get("REPLICA_API_KEY", "").strip()
        key_source = "REPLICA_API_KEY"

    detected_provider = ""
    detected_base = ""
    detected_model = ""
    if not api_key:
        for env_name, prov_default, url_default, model_default in _ENV_PROVIDER_DEFAULTS:
            candidate = env.get(env_name, "").strip()
            if not candidate:
                continue
            if raw_provider != "auto" and raw_provider != prov_default:
                continue
            api_key = candidate
            key_source = env_name
            detected_provider = prov_default
            detected_base = url_default
            detected_model = model_default
            if env_name == "OPENAI_API_KEY":
                detected_base = env.get("OPENAI_BASE_URL", "").strip() or url_default
                detected_model = env.get("OPENAI_MODEL", "").strip() or model_default
            elif env_name == "ANTHROPIC_API_KEY":
                detected_base = env.get("ANTHROPIC_BASE_URL", "").strip() or url_default
            break

    final_provider = raw_provider
    if final_provider == "auto":
        if "anthropic.com" in resolved_base.lower():
            final_provider = "anthropic"
        elif detected_provider:
            final_provider = detected_provider
        else:
            final_provider = "openai"

    if not resolved_base:
        if detected_base:
            resolved_base = detected_base
        elif final_provider == "anthropic":
            resolved_base = env.get("ANTHROPIC_BASE_URL", "").strip() or "https://api.anthropic.com"
        else:
            resolved_base = env.get("OPENAI_BASE_URL", "").strip() or "https://api.openai.com/v1"

    if not resolved_model:
        if detected_model:
            resolved_model = detected_model
        elif final_provider == "anthropic":
            resolved_model = "claude-sonnet-4-5"
        else:
            resolved_model = env.get("OPENAI_MODEL", "").strip() or "gpt-4o-mini"

    is_local = _is_local_url(resolved_base)
    if not api_key and is_local:
        # Non-secret sentinel required by OpenAI-compatible client headers for local endpoints (e.g. Ollama).
        api_key = "local-endpoint-unused"
        key_source = "local-endpoint"

    if require_key and not api_key:
        raise ValueError(
            "No BYOK API key found. Export one of OPENAI_API_KEY / DEEPSEEK_API_KEY / "
            "OPENROUTER_API_KEY / ANTHROPIC_API_KEY / REPLICA_API_KEY, pass --api-key-env <VAR>, "
            "or point --base-url at a local OpenAI-compatible server (e.g. http://localhost:11434/v1). "
            "You can also pass --dry-run to inspect the compiled prompt offline."
        )

    final_temp = (
        float(temperature)
        if temperature is not None
        else float(file_cfg.get("temperature", 0.4))
    )
    final_max_tokens = (
        int(max_tokens)
        if max_tokens is not None
        else int(file_cfg.get("max_tokens", 1200))
    )
    final_timeout = (
        int(timeout)
        if timeout is not None
        else int(file_cfg.get("timeout", 60))
    )

    return {
        "provider": final_provider,
        "base_url": resolved_base.rstrip("/"),
        "model": resolved_model,
        "api_key": api_key,
        "key_source": key_source or "unset",
        "temperature": final_temp,
        "max_tokens": final_max_tokens,
        "timeout": final_timeout,
    }


def _openai_endpoint(base_url: str) -> str:
    clean = base_url.rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    return f"{clean}/chat/completions"


def _anthropic_endpoint(base_url: str) -> str:
    clean = base_url.rstrip("/")
    if clean.endswith("/v1/messages"):
        return clean
    if clean.endswith("/v1"):
        return f"{clean}/messages"
    return f"{clean}/v1/messages"


def _extract_openai_text(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError(f"BYOK OpenAI-compatible response missing choices: {data}")
    msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
    content = msg.get("content", "")
    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        ]
        content = "".join(parts)
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("BYOK OpenAI-compatible response returned empty content.")
    return content.strip()


def _extract_anthropic_text(data: dict[str, Any]) -> str:
    blocks = data.get("content")
    if not isinstance(blocks, list) or not blocks:
        raise RuntimeError(f"BYOK Anthropic response missing content blocks: {data}")
    parts = [
        block.get("text", "")
        for block in blocks
        if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
    ]
    text = "".join(parts).strip()
    if not text:
        raise RuntimeError("BYOK Anthropic response returned empty text content.")
    return text


def call_byok_chat(messages: list[dict[str, str]], config: dict[str, Any]) -> str:
    """Call an OpenAI-compatible or Anthropic BYOK chat endpoint using only stdlib urllib."""
    provider = config["provider"]
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "replica-byok/0.3",
    }

    if provider == "anthropic":
        url = _anthropic_endpoint(config["base_url"])
        headers["x-api-key"] = config["api_key"]
        headers["anthropic-version"] = "2023-06-01"
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        chat_msgs = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
            if m["role"] != "system"
        ]
        body: dict[str, Any] = {
            "model": config["model"],
            "max_tokens": config["max_tokens"],
            "temperature": config["temperature"],
            "messages": chat_msgs,
        }
        if system_parts:
            body["system"] = "\n\n".join(system_parts)
    else:
        url = _openai_endpoint(config["base_url"])
        headers["Authorization"] = f"Bearer {config['api_key']}"
        body = {
            "model": config["model"],
            "temperature": config["temperature"],
            "max_tokens": config["max_tokens"],
            "messages": messages,
        }

    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    opener = (
        urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if _is_local_url(url)
        else urllib.request.build_opener()
    )
    try:
        with opener.open(req, timeout=config["timeout"]) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"BYOK HTTP {exc.code} from {url}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"BYOK connection failed for {url}: {exc.reason}") from exc

    data = json.loads(raw)
    if provider == "anthropic":
        return _extract_anthropic_text(data)
    return _extract_openai_text(data)


def build_stage1_messages(
    pack_markdown: str,
    *,
    mode: str,
    scene: str,
    instruction: str,
    source_text: str | None = None,
    plain_text: bool = True,
) -> list[dict[str, str]]:
    """Build clean positive Stage-1 generation messages without negative-list pollution."""
    fmt_rule = (
        "Output plain text only (zero Markdown **bold**, headings, or backticks)."
        if plain_text
        else "Keep formatting clean and lightweight."
    )
    scene_spec = get_output_scene_spec(scene)
    if scene == "sms":
        scene_rule = "Keep it crisp and natural like a direct message (2-4 short sentences, no formal email salutation)."
    elif scene == "speech":
        scene_rule = "Keep clauses short and speakable."
    elif scene == "resume":
        scene_rule = (
            f"Write strict formal engineering specification (casualness={scene_spec['casualness']}): "
            "zero colloquialisms, zero hype, every claim anchored to a verifiable mechanism or metric."
        )
    elif scene == "outreach":
        scene_rule = (
            f"Write calm, low-casualness peer outreach (casualness={scene_spec['casualness']}): "
            "skip sycophancy, lead with concrete verifiable fit, and end with one direct question."
        )
    else:
        scene_rule = "Lead with the concrete point and keep sentences direct and grounded."

    system_lines = [
        "You are writing in the author's exact personal voice based on the compiled Replica scene packet below.",
        "Follow these Stage-1 principles:",
        "1. Match the cadence, sentence rhythm, and restraint shown in the author's positive voice exemplars.",
        f"2. {scene_rule}",
        "3. Preserve every concrete number, date, metric, identifier, and URL verbatim. Never invent facts.",
        f"4. {fmt_rule}",
        "Use stable names for each concept. Preserve meaningful corrections, ordered steps and causal links. Keep useful repetition and the author's punctuation.",
        "5. Output ONLY the final ready-to-send text with no preamble, explanation, or surrounding quotes.",
    ]
    if pack_markdown.strip():
        system_lines.extend(["", "## Compiled Replica Scene Packet", "", pack_markdown.strip()])

    if mode == "rewrite":
        user_lines = [
            "Rewrite the source text below into the author's natural voice and rhythm while preserving 100% of its facts, numbers, dates, and URLs.",
            "Make the smallest useful edits. Preserve qualifications, quotations, headings, and list order. Leave sound sentences unchanged.",
        ]
        if instruction.strip():
            user_lines.append(f"Additional guidance: {instruction.strip()}")
        user_lines.extend(["", "<source_text>", (source_text or "").strip(), "</source_text>"])
    else:
        user_lines = [
            f"Target scene: {scene}",
            f"Task: {instruction.strip()}",
        ]
        if source_text and source_text.strip():
            user_lines.extend(["", "<reference_facts>", source_text.strip(), "</reference_facts>"])

    return [
        {"role": "system", "content": "\n".join(system_lines)},
        {"role": "user", "content": "\n".join(user_lines)},
    ]


def _run_deterministic_gate(
    candidate: str,
    *,
    scene: str,
    plain_text: bool,
    strict: bool,
    cfg: dict[str, Any] | None,
    priv: dict[str, Any] | None,
    lex: dict[str, Any] | None,
    before_text: str | None,
) -> dict[str, Any]:
    register = SCENE_TO_REGISTER.get(scene, scene)
    l1_limits = cfg["l1_limits"] if (cfg and cfg["register"] == register) else None
    res = lint_text(
        candidate,
        plain_text=plain_text,
        register=register,
        l1_limits=l1_limits,
        extra_banned=cfg["extra_banned"] if cfg else None,
        disabled_rules=cfg["disabled_rules"] if cfg else None,
        privacy_terms=priv["blocked_terms"] if priv else None,
        privacy_patterns=priv["blocked_patterns"] if priv else None,
        personal_zero_hit_terms=lex["zero_hit_terms"] if lex else None,
    )
    fact_gate = verify_edit(before_text, candidate) if before_text is not None else None
    privacy_blocked = any(d["rule_id"] == "privacy-leak" for d in res["defects"])
    required, advisory = review_findings(res) if strict else (res["defects"], res["suggestions"])
    if privacy_blocked:
        required = [d for d in required if d["rule_id"] == "privacy-leak"]
        advisory = []
        fact_gate = None
    ok = (
        not required
        and (fact_gate is None or bool(fact_gate["ok"]))
    )
    return {
        "ok": ok,
        "privacy_blocked": privacy_blocked,
        "register": register,
        "lexicon_active": bool(lex and lex["active"]),
        "must_fix": required,
        "suggestions": advisory,
        "fact_gate": fact_gate,
    }


def build_repair_message(draft: str, gate: dict[str, Any], *, plain_text: bool) -> str:
    """Build a surgical Stage-2 repair instruction referencing only exact gate findings."""
    lines = [
        "Your previous draft failed Replica's deterministic outbound gate. Fix ONLY the flagged items below and return ONLY the revised text:",
        "",
        "### Flagged Gate Findings",
    ]
    for item in gate["must_fix"]:
        quote = "[REDACTED]" if item["rule_id"] == "privacy-leak" else item["quote"]
        lines.append(f"- [MUST FIX] L{item['line']} {item['rule_id']}: {item['message']} | span={quote}")

    fact_gate = gate.get("fact_gate")
    if fact_gate and not fact_gate["ok"]:
        if fact_gate["dropped"]:
            lines.append(f"- [FACT DROPPED] Restore these missing tokens verbatim: {fact_gate['dropped']}")
        if fact_gate["fabricated"]:
            lines.append(f"- [FACT FABRICATED] Remove invented tokens not in source: {fact_gate['fabricated']}")
        if fact_gate["second_order_slop"]:
            lines.append(f"- [NEW WORDING] Restore the original phrasing for: {fact_gate['second_order_slop']}")

    lines.append("")
    if plain_text:
        lines.append("Keep plain text only (zero Markdown). Keep the author's natural voice and every fact/number/URL intact.")
    else:
        lines.append("Keep the author's natural voice and every fact/number/URL intact.")
    if not gate["privacy_blocked"]:
        lines.extend(["", "<previous_draft>", draft, "</previous_draft>"])
    else:
        lines.append("Remove every restricted confidential term completely before replying.")
    return "\n".join(lines)


def run_byok_pipeline(
    *,
    mode: str,
    instruction: str,
    scene: str = "email",
    bundle_dir: Path | None = None,
    to: str = "",
    topic: str = "",
    shots: int = 3,
    source_text: str | None = None,
    before_text: str | None = None,
    plain_text: bool | None = None,
    strict: bool = True,
    minimal: bool = False,
    max_retries: int = 2,
    dry_run: bool = False,
    provider: str = "auto",
    base_url: str | None = None,
    model: str | None = None,
    api_key_env: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout: int | None = None,
    caller: Callable[[list[dict[str, str]], dict[str, Any]], str] | None = None,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run Replica's 2-stage BYOK pipeline: Stage-1 pack+generate -> Stage-2 deterministic gate+repair."""
    if mode not in ("draft", "rewrite"):
        raise ValueError(f"Unknown mode {mode!r}; expected 'draft' or 'rewrite'.")
    if mode == "rewrite" and not (source_text and source_text.strip()):
        raise ValueError("rewrite mode requires non-empty source_text.")

    use_plain = (scene in ("sms", "email", "outreach", "resume")) if plain_text is None else plain_text
    pack_scene_name = scene if scene in VALID_SCENES else "email"

    pack_res = None
    pack_markdown = ""
    cfg = None
    priv = None
    lex = None
    if bundle_dir is not None:
        pack_res = pack_scene(
            bundle_dir,
            scene=pack_scene_name,
            to=to,
            topic=topic,
            allow_private=False,
            max_exemplars=shots,
        )
        pack_markdown = pack_res["markdown"]
        toml_p = bundle_dir / "replica.toml"
        priv_p = bundle_dir / "privacy.toml"
        lex_p = bundle_dir / "lexicon.json"
        if toml_p.exists():
            cfg = load_linter_config(toml_p)
        if priv_p.exists():
            priv = load_privacy_config(priv_p)
        if lex_p.exists():
            lex = load_personal_lexicon(lex_p)

    if minimal and mode != 'rewrite':
        raise ValueError('Minimal edits require rewrite mode')

    def private(text: str) -> bool:
        return bool(priv and check_privacy(text, blocked_terms=priv['blocked_terms'], blocked_patterns=priv['blocked_patterns']))

    if priv and any(private(part) for part in (source_text or '', before_text or '', instruction, pack_markdown)):
        raise ValueError('Privacy gate: input withheld before model call')

    byok_cfg = resolve_byok_config(
        bundle_dir=bundle_dir,
        provider=provider,
        base_url=base_url,
        model=model,
        api_key_env=api_key_env,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        require_key=not dry_run and caller is None,
        environ=environ,
    )

    if minimal:
        analysis = measure(source_text or '', disabled=cfg['disabled_rules'] if cfg else ())
        hints = '；'.join(row['name'] + ' ' + ','.join(map(str, row['lines'][:8]))
                         for row in analysis['metrics'].values() if row['lines'])
        messages = [
            {'role': 'system', 'content': GUIDANCE + ('\n' + pack_markdown if pack_markdown else '')},
            {'role': 'user', 'content': f'场景：{scene}。{instruction}\n候选行（不是必改项）：{hints or "无"}。'
                                        '保留作者惯用称谓、抽查范围和实际承诺；不得为调节节奏改句长，保留原有比喻。'
                                        f'\n原稿：\n{numbered(source_text or "")}'},
        ]
    else:
        messages = build_stage1_messages(
            pack_markdown, mode=mode, scene=scene, instruction=instruction,
            source_text=source_text, plain_text=use_plain,
        )

    safe_cfg = {
        "provider": byok_cfg["provider"],
        "base_url": byok_cfg["base_url"],
        "model": byok_cfg["model"],
        "key_source": byok_cfg["key_source"],
        "temperature": byok_cfg["temperature"],
        "max_tokens": byok_cfg["max_tokens"],
    }

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "mode": mode,
            "scene": scene,
            "bundle": str(bundle_dir) if bundle_dir else None,
            "llm": safe_cfg,
            "messages": messages,
            "text": "",
            "attempts": 0,
            "gate": None,
        }

    effective_before = source_text if mode == "rewrite" else before_text
    invoke = caller or call_byok_chat
    history = list(messages)
    attempts = 0
    candidate = ""
    gate: dict[str, Any] = {}
    revision = None

    for attempt in range(max_retries + 1):
        attempts = attempt + 1
        candidate = invoke(history, byok_cfg).strip()
        if minimal:
            try:
                plan = json.loads(candidate.removeprefix('```json').removesuffix('```'))
                if priv and private(json.dumps(plan, ensure_ascii=False)):
                    raise ValueError('Private edit plan withheld')
                revision = apply_edits(source_text or '', plan)
            except ValueError as exc:
                if attempt >= max_retries:
                    raise ValueError(f'Invalid revision: {exc}') from exc
                history = [*messages, {'role': 'user', 'content': f'{exc}. Return corrected JSON edits against the original.'}]
                continue
            candidate = revision['text']
        gate = _run_deterministic_gate(
            candidate,
            scene=scene,
            plain_text=use_plain,
            strict=strict,
            cfg=cfg,
            priv=priv,
            lex=lex,
            before_text=effective_before,
        )
        if gate["ok"] or attempt >= max_retries:
            break
        if minimal:
            history = [*messages, {'role': 'user', 'content': 'Correct these issues using JSON edits against the original: ' +
                        ', '.join(item['rule_id'] for item in gate['must_fix'])}]
            continue
        history = list(messages)
        if not gate["privacy_blocked"]:
            history.append({"role": "assistant", "content": candidate})
        history.append(
            {
                "role": "user",
                "content": build_repair_message(candidate, gate, plain_text=use_plain),
            }
        )

    return {
        "ok": bool(gate.get("ok")),
        "dry_run": False,
        "mode": mode,
        "scene": scene,
        "bundle": str(bundle_dir) if bundle_dir else None,
        "llm": safe_cfg,
        "attempts": attempts,
        "privacy_blocked": bool(gate.get("privacy_blocked")),
        "text": "" if gate.get("privacy_blocked") else candidate,
        "gate": gate,
        **({'applied': revision['applied'], 'retained': revision['retained']} if revision and not gate['privacy_blocked'] else {}),
    }

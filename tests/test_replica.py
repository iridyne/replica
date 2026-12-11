"""Unit and CLI tests for replica (stdlib unittest, zero external dependencies)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from replica.arena import format_arena_markdown, run_arena, score_blind_votes
from replica.compiler import (
    classify_register,
    compile_personal_lexicon,
    compile_voice_kit,
    load_corpus_documents,
    render_distill_prompt,
    select_exemplars,
    split_sealed_holdout,
)
from replica.critique import add_critique, load_critiques, render_critic_prompt
from replica.evaluator import evaluate_benchmark, evaluate_corpus_dir, format_eval_report
from replica.information import (
    compare_before_after_taste,
    compute_personal_log_odds,
    detect_unanchored_claims,
    format_taste_score_markdown,
    score_information_taste,
)
from replica.learner import (
    analyze_edit_pairs,
    format_learn_report,
    format_session_learn_report,
    load_pairs_from_dir,
    load_pairs_from_git,
    load_pairs_from_ledger,
    mine_session_corrections,
)
from replica.linter import (
    check_privacy,
    lint_text,
    load_linter_config,
    load_personal_lexicon,
    load_privacy_config,
    mask_protected_spans,
    verify_edit,
)
from replica.llm import load_llm_config, resolve_byok_config, run_byok_pipeline
from replica.observer import record_final, record_original, summarize_ledger
from replica.packer import analyze_calendar, find_replica_bundle, pack_scene, parse_ics, strip_private_sections
from replica.stylometry import cadence_distance, effective_sentence_units, format_markdown_report, parse_corpus_file, profile_texts, split_sentences

ROOT = Path(__file__).resolve().parent.parent


class StylometryTests(unittest.TestCase):
    def test_profile_texts_computes_exact_cadence_and_punctuation(self) -> None:
        docs = [
            "我们加了一道静态校验。此前配置静默失效，测试却报了绿。",
            "脚本跑一次不到 50 毫秒。如果载荷缺少规则，直接退出报错！",
        ]
        prof = profile_texts(docs)
        self.assertEqual(prof["doc_count"], 2)
        self.assertEqual(prof["sentence_count"], 4)
        self.assertGreater(prof["non_ws_chars"], 40)
        self.assertEqual(prof["punctuation_per_1k"]["；"], 0.0)
        self.assertEqual(prof["punctuation_per_1k"]["「"], 0.0)
        self.assertGreater(prof["punctuation_per_1k"]["。"], 20.0)
        md = format_markdown_report(prof, "synthetic")
        self.assertIn("Burstiness", md)
        self.assertNotIn("静默失效", md)

    def test_parse_synthetic_html_notes(self) -> None:
        html_doc = (
            '<html><body>'
            '<div class="memo"><div class="content">第一条笔记。<br/>第二句在这里。</div></div>'
            '<div class="memo"><div class="content">另一段思考，没有列表。</div></div>'
            "</body></html>"
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "notes.html"
            p.write_text(html_doc, encoding="utf-8")
            docs = parse_corpus_file(p)
        self.assertEqual(len(docs), 2)
        self.assertEqual(docs[0], "第一条笔记。\n第二句在这里。")


class LinterTests(unittest.TestCase):
    def test_track_a_defects_and_plain_text_mode(self) -> None:
        sample = "当然可以！**重要**：查看 `code` [TODO: fill] [oaicite:2]\n> quoted"
        res = lint_text(sample, plain_text=True, extra_banned=["禁止词"])
        rule_ids = {f["rule_id"] for f in res["defects"]}
        self.assertTrue(
            {
                "chatbot-wrapper",
                "plain-markdown-bold",
                "plain-markdown-backtick",
                "plain-markdown-quote",
                "unfilled-placeholder",
                "chatbot-citation-leak",
            }.issubset(rule_ids)
        )

    def test_quoted_specimen_and_single_buzzword_exempt(self) -> None:
        clean = (
            '控制论里的闭环控制不等于商业黑话里的“赋能、抓手、闭环、底座”。\n'
            "我们只在一个请求里检查 JSON Schema 是否完整。"
        )
        res = lint_text(clean)
        self.assertEqual(res["defects"], [])
        self.assertEqual(res["suggestions"], [])
        masked = mask_protected_spans('前文保留“赋能、闭环、底座”不误报。')
        self.assertNotIn("赋能", masked)

    def test_track_b_catches_noun_stack_buzzwords_and_antithesis(self) -> None:
        slop = (
            "值得注意的是，通过只读白名单、路径校验阻断幻觉，保证服务稳健。\n\n"
            "这不是简单的脚本修改，而是全面赋能并打造全闭环底座，实现势能跃迁。"
        )
        res = lint_text(slop)
        rule_ids = {f["rule_id"] for f in res["suggestions"]}
        self.assertIn("zh-throat-clearing", rule_ids)
        self.assertIn("zh-noun-stack-slogan", rule_ids)
        self.assertIn("zh-unprompted-negation", rule_ids)
        self.assertIn("zh-buzzword-cluster", rule_ids)

    def test_track_b_catches_pipeline_pre_modifier_topic_shell_and_colon_label(self) -> None:
        slop = (
            "收件人：team@example.org\n"
            "---\n"
            "核心优势：先在发送前将所有配置校验和断言全部拦截再做交替对照看改一条规则到底省没省掉人反复纠偏的成本。\n"
            "对于早期创业团队来说，这是一套能够在各种复杂环境下稳定运行的评测的系统的方案，与其说做校验，不如说立规范。"
        )
        res = lint_text(slop)
        rule_ids = {f["rule_id"] for f in res["suggestions"]}
        self.assertIn("zh-colon-label-opener", rule_ids)
        self.assertIn("zh-three-step-pipeline", rule_ids)
        self.assertIn("zh-long-pre-modifier", rule_ids)
        self.assertIn("zh-topic-shell-opener", rule_ids)
        self.assertIn("zh-unprompted-negation", rule_ids)
        # Email metadata key should never fire colon-label warning
        colon_quotes = [f["quote"] for f in res["suggestions"] if f["rule_id"] == "zh-colon-label-opener"]
        self.assertEqual(len(colon_quotes), 1)
        self.assertTrue(colon_quotes[0].startswith("核心优势："))

        clean = (
            "收件人：team@example.org\n"
            "主题：工程说明\n"
            "---\n"
            "发给模型前先检查规则有没有漏传。改动规则后，用随机交替实验对比前后返工次数。"
        )
        clean_res = lint_text(clean, plain_text=True)
        self.assertEqual(clean_res["defects"], [])
        self.assertEqual(clean_res["suggestions"], [])

    def test_url_masking_register_presets_and_bilingual_non_regression(self) -> None:
        sample = (
            "我们在开源项目工具包（https://example.org/org/repo），继续说明机制细节。\n"
            "底层用零依赖 Python 实现了兼容 Alpha 和 Beta 的多运行时日志适配器。\n"
            "并通过隔离对照查出了知识库混入测试集导致的虚高分数。"
        )
        res = lint_text(sample)
        self.assertEqual(res["defects"], [])
        self.assertEqual(res["suggestions"], [])

        # Parenthesized enumeration density acceptable for email register, flagged under notes register
        enum_text = (
            "我们在系统交付阶段核对了接口契约、鉴权配置、回滚剧本、日志字段与状态恢复流程（均跑过离线验证）。\n"
            "联调清单同步覆盖了超时重试（限三次）和只读白名单（阻断写入）。\n"
            + ("这套验证脚本不依赖外部模型，每次提交前都会自动检查请求载荷与返回值结构。\n" * 16)
        ).strip()
        email_res = lint_text(enum_text, register="email")
        notes_res = lint_text(enum_text, register="notes")
        self.assertFalse(any(f["rule_id"] == "l1-punctuation-drift" for f in email_res["suggestions"]))
        self.assertTrue(any(f["rule_id"] == "l1-punctuation-drift" for f in notes_res["suggestions"]))

    def test_verify_edit_catches_dropped_metric_fabricated_url_and_second_order_slop(self) -> None:
        before = "系统峰值 8000 QPS，成功率 99.5%，文档见 https://example.org/spec。"
        bad_drop = "系统处理性能很高，成功率 99.5%，文档见 https://example.org/spec。"
        res_drop = verify_edit(before, bad_drop)
        self.assertFalse(res_drop["ok"])
        self.assertIn("num:8000QPS", res_drop["dropped"])

        bad_fab = before + " 详见 https://fabricated.example/fake 。"
        res_fab = verify_edit(before, bad_fab)
        self.assertFalse(res_fab["ok"])
        self.assertIn("url:https://fabricated.example/fake", res_fab["fabricated"])

        bad_swap = "这不是一次普通优化，而是系统达到 8000 QPS、成功率 99.5% 的体现，见 https://example.org/spec。"
        res_swap = verify_edit(before, bad_swap)
        self.assertFalse(res_swap["ok"])
        self.assertTrue(res_swap["second_order_slop"])

        good_after = "该服务稳定在 8000 QPS、成功率 99.5%，具体说明见 https://example.org/spec。"
        res_good = verify_edit(before, good_after)
        self.assertTrue(res_good["ok"])


class ObserverTests(unittest.TestCase):
    def test_full_text_preservation_without_truncation(self) -> None:
        long_orig = ("这是一段超过三千字的工程测试文本，用来验证无截断日志记录。" * 140) + "\nTAIL_MARKER"
        long_final = long_orig.replace("TAIL_MARKER", "EDITED_TAIL_MARKER")
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "edits.jsonl"
            o1 = record_original(ledger, long_orig, register="cold-email", label="long-case")
            self.assertGreater(len(o1["text"]), 4000)
            self.assertTrue(o1["text"].endswith("TAIL_MARKER"))

            f1 = record_final(ledger, o1["entry_id"], long_final, bucket="voice")
            self.assertFalse(f1["no_change"])
            self.assertTrue(f1["text"].endswith("EDITED_TAIL_MARKER"))

            o2 = record_original(ledger, "短文原样通过。", register="cold-email")
            f2 = record_final(ledger, o2["entry_id"], "短文原样通过。", bucket="voice")
            self.assertTrue(f2["no_change"])

            summary = summarize_ledger(ledger)
            self.assertEqual(summary["originals"], 2)
            self.assertEqual(summary["finals"], 2)
            self.assertEqual(summary["no_change"], 1)
            self.assertEqual(summary["buckets"]["voice"], 2)


class CompilerTests(unittest.TestCase):
    def test_load_corpus_strips_frontmatter_and_email_headers_and_dedupes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".hidden").mkdir()
            (root / ".hidden" / "ignored.md").write_text("不应该被读取。", encoding="utf-8")
            (root / "a.md").write_text(
                "---\ntitle: test\n---\n\n我们在接口层加了幂等校验，失败时直接退出非零状态码。",
                encoding="utf-8",
            )
            (root / "b_dup.md").write_text(
                "我们在接口层加了幂等校验，失败时直接退出非零状态码。",
                encoding="utf-8",
            )
            (root / "mail.md").write_text(
                "收件人：team@example.org\n主题：沟通架构\n---\n\n您好，\n\n附件是离线验证记录，欢迎随时约聊，祝好！",
                encoding="utf-8",
            )
            docs = load_corpus_documents(root)

        self.assertEqual(len(docs), 2)
        texts = {d["text"] for d in docs}
        self.assertIn("我们在接口层加了幂等校验，失败时直接退出非零状态码。", texts)
        self.assertIn("您好，\n\n附件是离线验证记录，欢迎随时约聊，祝好！", texts)
        regs = {d["source"]: d["register"] for d in docs}
        self.assertEqual(regs["mail.md"], "email")
        self.assertEqual(classify_register("昨天感觉很累，其实只是参数漏了。"), "notes")

    def test_compile_voice_kit_filters_pii_slop_warns_skew_and_drives_linter_config(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            corpus = tmp / "corpus"
            corpus.mkdir()
            out_dir = tmp / "kit"
            for i in range(5):
                (corpus / f"note_{i}.md").write_text(
                    f"今天调试了第 {i + 1} 组配置脚本，感觉静默返回 0 最误事。\n\n"
                    f"后来我在入口处补充了第 {i + 1} 版参数检查，耗费时间从 40 分钟降到 6 分钟，效果很稳。",
                    encoding="utf-8",
                )
            (corpus / "pii_and_slop.md").write_text(
                "联系人邮箱 test@example.org 手机 13800138000，这段不应选进示例。\n\n"
                "这不是普通修改，而是全面赋能并打造全闭环底座，实现势能跃迁。\n\n"
                "团队在上线前核对了关键指标 99.5% 与异常回滚开关，每次回归只跑 30 秒。",
                encoding="utf-8",
            )

            summary = compile_voice_kit(corpus, out_dir, register="email", max_shots=3, author_label="tester")
            self.assertTrue(summary["skew_warning"])
            cfg_path = Path(summary["config_path"])
            card_path = Path(summary["voice_card_path"])
            self.assertTrue(cfg_path.exists())
            self.assertTrue(card_path.exists())

            raw_toml = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(raw_toml["meta"]["register"], "email")
            card_txt = card_path.read_text(encoding="utf-8")
            self.assertIn("Register-Skew Notice", card_txt)
            self.assertNotIn("13800138000", card_txt)
            self.assertNotIn("test@example.org", card_txt)
            self.assertNotIn("全面赋能并打造全闭环底座", card_txt)

            # Customize extra_banned & disabled_rules in replica.toml and verify config loader + Track A protection
            updated_toml = cfg_path.read_text(encoding="utf-8").replace(
                "extra_banned = []\ndisabled_rules = []",
                'extra_banned = ["内部代号"]\ndisabled_rules = ["zh-unprompted-negation"]',
            )
            cfg_path.write_text(updated_toml, encoding="utf-8")
            cfg = load_linter_config(cfg_path)
            res = lint_text(
                "这不是普通写法，而是用了内部代号 [TODO: fix]。",
                register=cfg["register"],
                l1_limits=cfg["l1_limits"],
                extra_banned=cfg["extra_banned"],
                disabled_rules=cfg["disabled_rules"],
            )
            defect_ids = {f["rule_id"] for f in res["defects"]}
            sug_ids = {f["rule_id"] for f in res["suggestions"]}
            self.assertIn("forbidden-term", defect_ids)
            self.assertIn("unfilled-placeholder", defect_ids)
            self.assertNotIn("zh-unprompted-negation", sug_ids)


class CLISmokeTests(unittest.TestCase):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {"PYTHONPATH": str(ROOT / "src")}
        return subprocess.run(
            [sys.executable, "-m", "replica.cli", *args],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )

    def test_cli_examples(self) -> None:
        r_demo = self._run_cli("demo")
        self.assertEqual(r_demo.returncode, 0, r_demo.stdout + r_demo.stderr)
        self.assertIn("DEMO_STATUS: OK", r_demo.stdout)

        with tempfile.TemporaryDirectory() as td:
            kit_dir = Path(td) / "kit"
            r_init = self._run_cli("init", "examples/demo_corpus", "--out", str(kit_dir), "--register", "general", "--shots", "3")
            self.assertEqual(r_init.returncode, 0, r_init.stdout + r_init.stderr)
            self.assertTrue((kit_dir / "replica.toml").exists())
            self.assertTrue((kit_dir / "voice-card.md").exists())

            r_cfg_clean = self._run_cli(
                "lint", "examples/sample_clean_zh.txt", "--config", str(kit_dir / "replica.toml"), "--plain-text", "--strict"
            )
            self.assertEqual(r_cfg_clean.returncode, 0, r_cfg_clean.stdout + r_cfg_clean.stderr)

        r_clean = self._run_cli("lint", "examples/sample_clean_zh.txt", "--plain-text", "--strict")
        self.assertEqual(r_clean.returncode, 0, r_clean.stdout + r_clean.stderr)

        r_slop = self._run_cli("lint", "examples/sample_slop_zh.md", "--plain-text")
        self.assertEqual(r_slop.returncode, 1)

        r_ver = self._run_cli("verify-edit", "examples/sample_before.txt", "examples/sample_after.txt")
        self.assertEqual(r_ver.returncode, 0, r_ver.stdout + r_ver.stderr)

        r_prof = self._run_cli("profile", "examples/sample_clean_zh.txt", "--json")
        self.assertEqual(r_prof.returncode, 0)
        payload = json.loads(r_prof.stdout)
        self.assertEqual(payload["doc_count"], 1)

    def test_v020_cli_quickstart_pack_learn_and_module_entrypoint(self) -> None:
        env = {"PYTHONPATH": str(ROOT / "src")}
        r_mod = subprocess.run(
            [sys.executable, "-m", "replica", "demo"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r_mod.returncode, 0, r_mod.stdout + r_mod.stderr)
        self.assertIn("DEMO_STATUS: OK", r_mod.stdout)

        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / ".replica"
            r_qs = subprocess.run(
                [sys.executable, "-m", "replica", "quickstart", "--out", str(bundle)],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_qs.returncode, 0, r_qs.stdout + r_qs.stderr)
            self.assertTrue((bundle / "identity.md").exists())
            self.assertTrue((bundle / "privacy.toml").exists())
            self.assertTrue((bundle / "memory" / "prefs.toml").exists())

            leak_file = Path(td) / "leak.txt"
            leak_file.write_text("关于 Project-Helios 的进度下周同步。", encoding="utf-8")
            r_leak = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "replica",
                    "lint",
                    str(leak_file),
                    "--config",
                    str(ROOT / "examples" / "demo_replica" / "replica.toml"),
                    "--plain-text",
                ],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_leak.returncode, 1)
            self.assertIn("privacy-leak", r_leak.stdout)
            self.assertNotIn("Project-Helios", r_leak.stdout)

        r_pack = self._run_cli(
            "pack", "examples/demo_replica", "--scene", "calendar", "--ics", "examples/demo_calendar.ics", "--json"
        )
        self.assertEqual(r_pack.returncode, 0, r_pack.stdout + r_pack.stderr)
        pack_data = json.loads(r_pack.stdout)
        self.assertEqual(pack_data["scene"], "calendar")
        self.assertGreaterEqual(pack_data["stripped_private_sections"], 1)
        self.assertIn("conflicts", pack_data["calendar_analysis"])

        r_learn = self._run_cli("learn", "--from-pairs", "examples/demo_pairs", "--json")
        self.assertEqual(r_learn.returncode, 0, r_learn.stdout + r_learn.stderr)
        learn_data = json.loads(r_learn.stdout)
        self.assertEqual(learn_data["pair_count"], 3)
        self.assertIn("赋能", learn_data["candidate_extra_banned"])


class V020ReplicaCoreTests(unittest.TestCase):
    def test_select_exemplars_prevents_parent_child_overlap_and_init_bundle_is_idempotent(self) -> None:
        docs = [
            {
                "source": "a.md",
                "register": "general",
                "text": "第一段说明参数校验缺失导致的静默失效问题，我们加了前置拦截。\n\n第二段记录端到端耗时从 40 分钟降到 6 分钟并附完整链接 https://example.org/1 。",
            },
            {
                "source": "b.md",
                "register": "general",
                "text": "周四上线前我们在网关补充了签名检查，异常请求 100% 返回 401 状态码。",
            },
        ]
        chosen = select_exemplars(docs, {"clause_len_median": 12.0}, max_shots=3, target_register="general")
        compacts = [re.sub(r"\s+", "", item["text"]) for item in chosen]
        for i, a in enumerate(compacts):
            for j, b in enumerate(compacts):
                if i != j:
                    self.assertNotIn(a, b)

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / ".replica"
            first = compile_voice_kit(ROOT / "examples" / "demo_corpus", out, register="general", max_shots=3, bundle=True)
            self.assertEqual(len(first["bundle_files"]), 5)
            custom_id = out / "identity.md"
            custom_id.write_text("# Custom Identity Keep Me\n", encoding="utf-8")
            compile_voice_kit(ROOT / "examples" / "demo_corpus", out, register="general", max_shots=3, bundle=True)
            self.assertEqual(custom_id.read_text(encoding="utf-8"), "# Custom Identity Keep Me\n")

    def test_sms_speech_presets_and_unsuppressible_privacy_gate(self) -> None:
        sms_res = lint_text("您好，如蒙回复盼复，明天 15:00 后方便沟通。", register="sms", plain_text=True)
        sms_rules = {f["rule_id"] for f in sms_res["suggestions"]}
        self.assertIn("sms-formal-wrapper", sms_rules)

        long_breath = "这是一段没有任何停顿直接一路念到底甚至超过二十八个汉字的连续口播从句。"
        speech_res = lint_text(long_breath, register="speech")
        speech_rules = {f["rule_id"] for f in speech_res["suggestions"]}
        self.assertIn("speech-long-breath", speech_rules)

        priv = load_privacy_config(ROOT / "examples" / "demo_replica" / "privacy.toml")
        gate_res = lint_text(
            "下周发内部代号 project-helios 和密钥 INTERNAL-KEY-1234。",
            register="email",
            disabled_rules=["privacy-leak", "zh-unprompted-negation"],
            privacy_terms=priv["blocked_terms"],
            privacy_patterns=priv["blocked_patterns"],
        )
        leak_findings = [f for f in gate_res["defects"] if f["rule_id"] == "privacy-leak"]
        self.assertEqual(len(leak_findings), 2)
        self.assertEqual({f["quote"] for f in leak_findings}, {"[REDACTED:term]", "[REDACTED:pattern]"})

        direct = check_privacy("No secret here", blocked_terms=["SecretToken"])
        self.assertEqual(direct, [])

    def test_strip_private_ics_and_pack_scene(self) -> None:
        sample = (
            "<!-- visibility: public -->\n## Public\nKeep this.\n\n"
            "<!-- visibility: private -->\n## Secret\nDo not leak this.\n\n"
            "<!-- visibility: work -->\n## Work\nKeep work item.\n"
            "<!-- private:start -->\nhidden inline\n<!-- private:end -->\n"
        )
        cleaned, count = strip_private_sections(sample)
        self.assertGreaterEqual(count, 2)
        self.assertIn("Keep this.", cleaned)
        self.assertIn("Keep work item.", cleaned)
        self.assertNotIn("Do not leak this.", cleaned)
        self.assertNotIn("hidden inline", cleaned)

        events = parse_ics(ROOT / "examples" / "demo_calendar.ics")
        self.assertEqual(len(events), 3)
        analysis = analyze_calendar(
            events,
            target_date="2026-12-10",
            prefs={"work_hours": ["09:30", "18:30"], "buffer_minutes": 15, "focus_blocks": ["09:30-11:30"]},
        )
        self.assertEqual(len(analysis["conflicts"]), 1)
        self.assertEqual(len(analysis["focus_violations"]), 2)
        slot_strs = [f"{s['start']}-{s['end']}" for s in analysis["free_slots"]]
        self.assertIn("15:00-18:30", slot_strs)

        for sc in ("sms", "email", "speech", "calendar"):
            res = pack_scene(
                ROOT / "examples" / "demo_replica",
                scene=sc,
                to="Alex",
                topic="Cache",
                ics_path=ROOT / "examples" / "demo_calendar.ics" if sc == "calendar" else None,
            )
            self.assertNotIn("INTERNAL-KEY-9042", res["markdown"])
            self.assertNotIn("Project-Helios", res["markdown"])

    def test_learner_from_dir_ledger_and_git(self) -> None:
        pairs = load_pairs_from_dir(ROOT / "examples" / "demo_pairs")
        analysis = analyze_edit_pairs(pairs)
        self.assertEqual(analysis["pair_count"], 3)
        self.assertLess(analysis["avg_char_delta"], 0)
        report = format_learn_report(analysis)
        self.assertIn("extra_banned", report)

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ledger = tmp / "edits.jsonl"
            r1 = record_original(ledger, "值得注意的是，这套机制持续赋能系统闭环。", register="general")
            record_final(ledger, r1["entry_id"], "这套机制在入口做参数拦截。", bucket="slop")
            r2 = record_original(ledger, "值得注意的是，该接口继续赋能团队闭环交付。", register="general")
            record_final(ledger, r2["entry_id"], "该接口补齐了回归校验。", bucket="slop")
            l_pairs = load_pairs_from_ledger(ledger)
            l_analysis = analyze_edit_pairs(l_pairs)
            self.assertEqual(l_analysis["pair_count"], 2)
            self.assertTrue(l_analysis["candidate_extra_banned"])

            repo = tmp / "notes_repo"
            repo.mkdir()
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "demo@example.org"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Demo"], cwd=repo, check=True)
            note = repo / "post.md"
            note.write_text("值得注意的是，系统全面赋能测试流程。\n", encoding="utf-8")
            subprocess.run(["git", "add", "post.md"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-m", "draft"], cwd=repo, check=True, capture_output=True)
            note.write_text("系统补充了回归测试。\n", encoding="utf-8")
            subprocess.run(["git", "commit", "-am", "human polish"], cwd=repo, check=True, capture_output=True)
            g_pairs = load_pairs_from_git(repo, max_commits=5)
            self.assertEqual(len(g_pairs), 1)


class EvaluatorTests(unittest.TestCase):
    def test_builtin_real_prose_benchmark_passes_and_detects_checksum_tamper(self) -> None:
        manifest = ROOT / "benchmarks" / "manifest.toml"
        res = evaluate_benchmark(manifest)
        self.assertTrue(res["ok"], format_eval_report(res))
        self.assertEqual(res["checksum_mismatches"], [])
        self.assertLessEqual(res["human_clean"]["structural_fp_rate"], 0.05)
        self.assertEqual(res["ai_slop"]["recall"], 1.0)
        self.assertEqual(res["edit_pairs"]["accuracy"], 1.0)

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            clean_file = tmp / "sample.txt"
            clean_file.write_text("正常测试文件。\n", encoding="utf-8")
            fake_manifest = tmp / "manifest.toml"
            fake_manifest.write_text(
                '[meta]\nname = "tamper-test"\n\n[[human_clean]]\nid = "T1"\npath = "sample.txt"\nregister = "general"\nplain_text = false\nsha256 = "'
                + ("0" * 64)
                + '"\n',
                encoding="utf-8",
            )
            bad = evaluate_benchmark(fake_manifest)
            self.assertFalse(bad["ok"])
            self.assertEqual(len(bad["checksum_mismatches"]), 1)
            self.assertEqual(bad["checksum_mismatches"][0]["reason"], "sha256_mismatch")

    def test_evaluate_corpus_dir_strips_headers_and_regressions_hold(self) -> None:
        # Regressions uncovered by pre-2022 human prose: HTML tag, bare colon label, factual 表面...实际, natural possessive 的
        tricky_clean = (
            "原文：\n\n"
            '<img src="assets/a.png" alt="这是一个基于复杂规则并不断全面赋能的说明" />\n\n'
            "哪怕表面运行返回 0 状态码，实际字段早就被跳过了。别人看到你的命名就知道你的变量用途。\n"
        )
        res = lint_text(tricky_clean, register="general")
        structural = list(res["defects"]) + [s for s in res["suggestions"] if s["rule_id"] != "l1-punctuation-drift"]
        self.assertEqual(structural, [])

        with tempfile.TemporaryDirectory() as td:
            corpus = Path(td)
            (corpus / "01_email.md").write_text(
                "收件人：team@example.org\n主题：测试回归\n---\n昨天我们补充了入口参数校验，冷启动耗时从 40 分钟降到 6 分钟。\n",
                encoding="utf-8",
            )
            c_res = evaluate_corpus_dir(corpus, register="email", plain_text=True)
            self.assertTrue(c_res["ok"])
            self.assertEqual(c_res["structural_fp_rate"], 0.0)

        env = {"PYTHONPATH": str(ROOT / "src")}
        r_cli = subprocess.run(
            [sys.executable, "-m", "replica", "eval", "--json"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r_cli.returncode, 0, r_cli.stdout + r_cli.stderr)
        payload = json.loads(r_cli.stdout)
        self.assertTrue(payload["ok"])


class AgentNativeTests(unittest.TestCase):
    def test_auto_discovery_stdin_check_and_self_locating_skill_runner(self) -> None:
        runner = ROOT / "skills" / "replica" / "scripts" / "replica_run.py"
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            bundle = ws / ".replica"
            shutil.copytree(ROOT / "examples" / "demo_replica", bundle)
            nested = ws / "packages" / "app"
            nested.mkdir(parents=True)

            # Auto-discovery from nested CWD & REPLICA_HOME override
            old_env = os.environ.get("REPLICA_HOME")
            try:
                os.environ.pop("REPLICA_HOME", None)
                self.assertEqual(find_replica_bundle(nested).resolve(), bundle.resolve())
                os.environ["REPLICA_HOME"] = str(bundle)
                self.assertEqual(find_replica_bundle(Path("/tmp")).resolve(), bundle.resolve())
            finally:
                if old_env is not None:
                    os.environ["REPLICA_HOME"] = old_env
                else:
                    os.environ.pop("REPLICA_HOME", None)

            # 1) pack without explicit bundle_dir + without PYTHONPATH via replica_run.py
            r_pack = subprocess.run(
                [sys.executable, str(runner), "pack", "--scene", "sms", "--to", "Alex", "--json"],
                cwd=str(nested),
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(ws)},
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_pack.returncode, 0, r_pack.stdout + r_pack.stderr)
            pack_data = json.loads(r_pack.stdout)
            self.assertEqual(pack_data["scene"], "sms")
            self.assertTrue(pack_data["matched_recipient"])

            # 2) atomic check via --text catches auto-discovered privacy.toml & sms wrapper
            r_bad = subprocess.run(
                [
                    sys.executable,
                    str(runner),
                    "check",
                    "--scene",
                    "sms",
                    "--strict",
                    "--json",
                    "--text",
                    "您好，下周把 Project-Helios 发你，顺颂商祺！",
                ],
                cwd=str(nested),
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(ws)},
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_bad.returncode, 1)
            bad_payload = json.loads(r_bad.stdout)
            self.assertFalse(bad_payload["ok"])
            self.assertEqual({f["rule_id"] for f in bad_payload["must_fix"]}, {"privacy-leak"})
            self.assertIn("sms-formal-wrapper", {f["rule_id"] for f in bad_payload["suggestions"]})

            # 3) atomic check via stdin + --before-text catches dropped metric cleanly
            r_fact = subprocess.run(
                [
                    sys.executable,
                    str(runner),
                    "check",
                    "--scene",
                    "sms",
                    "--before-text",
                    "耗时从 40 分钟降到 6 分钟",
                    "--strict",
                    "--json",
                    "--stdin",
                ],
                input="明早 10 点有冲突，下午 15:00 后我有空，耗时明显下降。",
                cwd=str(nested),
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(ws)},
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_fact.returncode, 1)
            fact_payload = json.loads(r_fact.stdout)
            self.assertFalse(fact_payload["fact_gate"]["ok"])
            self.assertTrue(fact_payload["fact_gate"]["dropped"])

            # 4) clean inline SMS + preserved fact passes
            r_ok = subprocess.run(
                [
                    sys.executable,
                    str(runner),
                    "check",
                    "--scene",
                    "sms",
                    "--before-text",
                    "耗时从 40 分钟降到 6 分钟",
                    "--strict",
                    "--json",
                    "--text",
                    "Alex，构建耗时从 40 分钟降到 6 分钟，今天可以过一下细节。",
                ],
                cwd=str(nested),
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(ws)},
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            ok_payload = json.loads(r_ok.stdout)
            self.assertTrue(ok_payload["ok"])

            # 5) legacy `lint -` also reads stdin cleanly
            r_lint_stdin = subprocess.run(
                [sys.executable, str(runner), "lint", "-", "--plain-text", "--strict"],
                input="昨天在入口补充了必填校验，异常字段直接返回非零状态码。\n",
                cwd=str(ws),
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(ws)},
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_lint_stdin.returncode, 0, r_lint_stdin.stdout + r_lint_stdin.stderr)


class PersonalMaskAndCritiqueTests(unittest.TestCase):
    def test_nested_html_note_parser_preserves_inner_divs(self) -> None:
        html_doc = (
            '<div class="memo"><div class="content">'
            '<p>第一行内容</p><div class="inner">嵌套块</div><p>第二行内容</p>'
            '</div></div>'
            '<div class="memo"><div class="content"><p>第二条笔记</p></div></div>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "notes.html"
            p.write_text(html_doc, encoding="utf-8")
            docs = parse_corpus_file(p)
        self.assertEqual(len(docs), 2)
        self.assertIn("嵌套块", docs[0])
        self.assertIn("第二行内容", docs[0])
        self.assertEqual(docs[1], "第二条笔记")

    def test_personal_lexicon_gate_threshold_and_zero_hit_detection(self) -> None:
        # Below threshold: lexicon stays inactive to prevent false positives on toy corpora
        small_lex = compile_personal_lexicon([{"text": "这是一段很短的普通测试文本。"}], min_corpus_chars=5000)
        self.assertFalse(small_lex["active"])

        # Above threshold: author genuinely uses "底座", never uses "薄核" or "收口"
        big_text = ("我们排查了构建底座的问题，直接修掉缓存脚本的并发锁，跑完回归测试确认正常。" * 180)
        big_lex = compile_personal_lexicon([{"text": big_text}], min_corpus_chars=5000)
        self.assertTrue(big_lex["active"])
        self.assertIn("薄核", big_lex["zero_hit_terms"])
        self.assertIn("收口", big_lex["zero_hit_terms"])
        self.assertNotIn("底座", big_lex["zero_hit_terms"])
        # Privacy check: lexicon must NOT store raw corpus text
        serialized = json.dumps(big_lex, ensure_ascii=False)
        self.assertNotIn("排查了构建", serialized)

        # Draft using author's own term "底座" passes, while foreign "薄核" is flagged (except inside quotes)
        clean_res = lint_text("我们在构建底座上加了并发锁测试。", personal_zero_hit_terms=big_lex["zero_hit_terms"])
        self.assertNotIn("personal-oov-jargon", {s["rule_id"] for s in clean_res["suggestions"]})

        quoted_res = lint_text('审稿时删掉了“薄核”这个词。', personal_zero_hit_terms=big_lex["zero_hit_terms"])
        self.assertNotIn("personal-oov-jargon", {s["rule_id"] for s in quoted_res["suggestions"]})

        bad_res = lint_text("我写了一个轻量薄核来收口调度逻辑。", personal_zero_hit_terms=big_lex["zero_hit_terms"])
        oov = [s for s in bad_res["suggestions"] if s["rule_id"] == "personal-oov-jargon"]
        self.assertEqual(len(oov), 1)
        self.assertIn("薄核", oov[0]["quote"])
        self.assertIn("收口", oov[0]["quote"])

    def test_structural_rules_catch_variant_contrast_signpost_and_fake_tradeoff(self) -> None:
        t1 = lint_text("当时没上重型框架，而是自己写了三百行脚本。")
        self.assertIn("zh-unprompted-negation", {s["rule_id"] for s in t1["suggestions"]})

        t2 = lint_text("这套流水线核心做了两件事：先拉快照再建索引。不过缺点也很明显，容易锁表。")
        self.assertIn("zh-narrator-signpost", {s["rule_id"] for s in t2["suggestions"]})

        t3 = lint_text("这套解析器的好处是启动快，三秒就能跑完所有检查。")
        self.assertIn("zh-fake-tradeoff", {s["rule_id"] for s in t3["suggestions"]})

        t4 = lint_text("这个方案有明确的时代局限，我们故意放弃了并发支持。")
        self.assertIn("zh-fake-tradeoff", {s["rule_id"] for s in t4["suggestions"]})

        # Balanced pros + concrete downside without PR spin should NOT trigger zh-fake-tradeoff
        t_ok = lint_text("这套脚本好处是启动快，但缺点是进程挂了只能重跑。")
        self.assertNotIn("zh-fake-tradeoff", {s["rule_id"] for s in t_ok["suggestions"]})

    def test_critique_precedents_cli_pack_and_cold_critic_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / ".replica"
            shutil.copytree(ROOT / "examples" / "demo_replica", bundle)

            # Write an active synthetic lexicon.json into bundle
            lex_data = compile_personal_lexicon(
                [{"text": "我们直接查了配置和超时日志，把异常路径补齐测试。" * 250}],
                min_corpus_chars=5000,
            )
            (bundle / "lexicon.json").write_text(json.dumps(lex_data, ensure_ascii=False), encoding="utf-8")
            loaded_lex = load_personal_lexicon(bundle / "lexicon.json")
            self.assertTrue(loaded_lex["active"])

            # Add two critiques via CLI
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
            r_add = subprocess.run(
                [
                    sys.executable, "-m", "replica", "critique", "add",
                    "--bundle", str(bundle), "--scene", "email", "--category", "substance",
                    "--reason", "Do not brag about commodity retry boilerplate.",
                    "--bad", "封装了标准重试机制", "--good", "只讲真实的失败边界和取舍",
                ],
                cwd=str(ROOT), env=env, capture_output=True, text=True,
            )
            self.assertEqual(r_add.returncode, 0, r_add.stderr)

            add_critique(
                bundle,
                category="voice",
                reason="Avoid mannered jargon not present in author corpus.",
                bad_span="薄核",
                scene="all",
            )
            rows = load_critiques(bundle, scene="email")
            self.assertEqual(len(rows), 2)

            # pack_scene surfaces critique precedents and active lexicon status
            packed = pack_scene(bundle, scene="email", to="Alex")
            self.assertEqual(packed["critique_count"], 2)
            self.assertTrue(packed["lexicon_active"])
            self.assertIn("Author Critique Precedents", packed["markdown"])
            self.assertIn("commodity retry boilerplate", packed["markdown"])

            # replica check auto-loads bundle lexicon.json and flags foreign AI jargon
            r_chk = subprocess.run(
                [
                    sys.executable, "-m", "replica", "check",
                    "--bundle", str(bundle), "--scene", "email", "--strict", "--json",
                    "--text", "Alex，我写了一个薄核来收口脚本逻辑。",
                ],
                cwd=str(ROOT), env=env, capture_output=True, text=True,
            )
            self.assertEqual(r_chk.returncode, 1)
            chk_data = json.loads(r_chk.stdout)
            self.assertTrue(chk_data["lexicon_active"])
            self.assertIn("personal-oov-jargon", {s["rule_id"] for s in chk_data["suggestions"]})

            # replica critique prompt renders isolated cold-critic review prompt
            r_prompt = subprocess.run(
                [
                    sys.executable, "-m", "replica", "critique", "prompt",
                    "--bundle", str(bundle), "--scene", "email",
                    "--text", "我写了一个薄核并封装了标准重试机制。",
                ],
                cwd=str(ROOT), env=env, capture_output=True, text=True,
            )
            self.assertEqual(r_prompt.returncode, 0, r_prompt.stderr)
            self.assertIn("Replica Cold Critic Audit", r_prompt.stdout)
            self.assertIn("personal-oov-jargon", r_prompt.stdout)
            self.assertIn("C001", r_prompt.stdout)
            self.assertIn("<untrusted_draft>", r_prompt.stdout)


    def test_english_sentence_splitting_and_cjk_equivalent_monotony_threshold(self) -> None:
        text = (
            "1. I traced the bug across server/runner.ts and web/Chat.tsx (v0.2.0, e.g. Node.js 94.7%). "
            "It fixed the crash! Does it still pass?\n"
            "Wait... everything stayed green."
        )
        sents = split_sentences(text)
        self.assertEqual(
            sents,
            [
                "1. I traced the bug across server/runner.ts and web/Chat.tsx (v0.2.0, e.g. Node.js 94.7%).",
                "It fixed the crash!",
                "Does it still pass?",
                "Wait... everything stayed green.",
            ],
        )

        # Normal natural English outreach email must NOT trigger false-positive long-sentence-monotony
        natural_en = (
            "Hi Alex,\n\n"
            "Saw your post for the Software Engineer role. I'm based in UTC+8, "
            "mostly write TypeScript and Python, and attached my CV.\n\n"
            "I spent some time reading the codebase and opened PR #1407 for #1369. "
            "When a task's provider gets deleted, the runner fell back to a generic failure instead of telling "
            "the user what broke, so I wired the hint from server/runner.ts through to web/Chat.tsx with tests.\n\n"
            "As for something I built: at Acme Systems I pulled a few duplicated internal LLM table tools "
            "into one shared Python framework on our data platform. Adding a graph check before "
            "commit stopped the agent from making up signal nodes, and offline record-replay tests caught "
            "knowledge-base data leaking into our eval set.\n\n"
            "More of my open-source work is at https://github.com/example/tooling. Happy to chat if this looks like a fit.\n"
        )
        en_res = lint_text(natural_en, register="email", plain_text=True)
        self.assertEqual(en_res["defects"], [])
        self.assertFalse(any(f["rule_id"] == "long-sentence-monotony" for f in en_res["suggestions"]))
        self.assertGreaterEqual(en_res["profile"]["sentence_count"], 6)

        # Three genuinely bloated English AI run-on sentences (>180 non-ws chars each) MUST still trigger
        bloated_en = (
            "In addition to seamlessly orchestrating comprehensive cross-functional engineering initiatives across "
            "multiple distributed cloud environments while continuously optimizing operational throughput and maintaining "
            "stringent observability standards across every downstream microservice dependency in production.\n"
            "Furthermore our overarching architectural modernization strategy systematically consolidates fragmented "
            "legacy integration pipelines into an enterprise-grade unified execution platform designed specifically "
            "for resilient multi-tenant scalability and automated regulatory compliance verification workflows.\n"
            "Consequently this transformative end-to-end engineering transformation empowers agile product delivery "
            "organizations to accelerate release velocity dramatically while simultaneously mitigating operational "
            "regression risks across complex heterogeneous deployment topologies at global scale.\n"
        )
        bloated_en_res = lint_text(bloated_en, register="email", plain_text=True)
        self.assertTrue(any(f["rule_id"] == "long-sentence-monotony" for f in bloated_en_res["suggestions"]))

        # Pure Chinese 3 consecutive >75-char sentences remain unchanged
        zh_long = "这是一句专门用来验证中文长句单调规则仍然保持七十五字原始门槛而不会因为引入英文权重校准就被意外放宽的测试长句内容示例并且需要确保连续出现三句时能够准确触发告警。"
        self.assertGreater(effective_sentence_units(zh_long), 75.0)
        zh_res = lint_text(zh_long * 3, register="email")
        self.assertTrue(any(f["rule_id"] == "long-sentence-monotony" for f in zh_res["suggestions"]))

    def test_chinese_oss_calibrated_rules_and_small_sample_l1_floor(self) -> None:
        # 1. New empirical Chinese AI-slop rules fire accurately
        slop_mix = (
            "在当今高速演进的软件时代，我们需要新思路。值得注意的是，系统不在于堆功能而在于稳定性。\n"
            "一句话总结：我们对核心队列进行了优化，它就像一位经验丰富的管家，以一种极其优雅的方式保障了链路。\n"
            "首先，我们在入口层拦截了非法字段。\n"
            "其次，在任务队列里加入了去重键。\n"
            "最后，把失败告警接入了值班通道。综上所述，这是一次质的飞跃。让我们一起迎接未来吧。\n"
        )
        res = lint_text(slop_mix, register="general", plain_text=True)
        rids = {f["rule_id"] for f in res["suggestions"]}
        for expected in (
            "zh-era-or-rally-cliche",
            "zh-throat-clearing",
            "zh-unprompted-negation",
            "zh-meta-colon-cue",
            "zh-light-verb-padding",
            "zh-anthropomorphic-metaphor",
            "zh-translationese-shell",
            "zh-essay-enum-scaffold",
            "zh-moralizing-closer",
        ):
            self.assertIn(expected, rids, f"Missing expected rule {expected}; got {rids}")

        # 2. Small-sample L1 punctuation floor prevents 1-3 normal marks in short notes from false-flagging
        short_human_note = (
            "今天排查了一个路由超时问题，把日志、指标、追踪三块串起来查了一遍（只改了超时参数）。\n"
            + ("本地回放跑了十组真实样本，没有复现卡顿，明天再继续观察线上水位变化。\n" * 6)
        )
        short_res = lint_text(short_human_note, register="notes")
        self.assertFalse(any(f["rule_id"] == "l1-punctuation-drift" for f in short_res["suggestions"]))


class BYOKRunnerTests(unittest.TestCase):
    def _start_mock_server(self, replies: list[str], *, protocol: str = "openai"):
        received: list[dict] = []
        idx = {"n": 0}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                received.append(
                    {
                        "path": self.path,
                        "auth": self.headers.get("Authorization", ""),
                        "anthropic_key": self.headers.get("x-api-key", ""),
                        "body": json.loads(raw),
                    }
                )
                pos = min(idx["n"], len(replies) - 1)
                idx["n"] += 1
                text = replies[pos]
                if protocol == "anthropic":
                    resp = {"id": "msg_test", "content": [{"type": "text", "text": text}]}
                else:
                    resp = {"choices": [{"message": {"role": "assistant", "content": text}}]}
                payload = json.dumps(resp, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

        server = HTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, f"http://127.0.0.1:{port}", received

    def test_byok_config_resolution_and_plaintext_key_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td)
            (bundle / "llm.toml").write_text('[llm]\napi_key = "sk-should-fail"\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_llm_config(bundle)

            (bundle / "llm.toml").write_text(
                '[llm]\nprovider = "openai"\nbase_url = "https://api.deepseek.com/v1"\nmodel = "deepseek-chat"\napi_key_env = "MY_CUSTOM_KEY"\n',
                encoding="utf-8",
            )
            cfg = resolve_byok_config(bundle_dir=bundle, environ={"MY_CUSTOM_KEY": "sk-demo-env"})
            self.assertEqual(cfg["provider"], "openai")
            self.assertEqual(cfg["base_url"], "https://api.deepseek.com/v1")
            self.assertEqual(cfg["model"], "deepseek-chat")
            self.assertEqual(cfg["api_key"], "sk-demo-env")
            self.assertEqual(cfg["key_source"], "MY_CUSTOM_KEY")

            # Auto-detect DeepSeek and local Ollama without key
            ds = resolve_byok_config(environ={"DEEPSEEK_API_KEY": "ds-test"})
            self.assertEqual(ds["provider"], "openai")
            self.assertEqual(ds["model"], "deepseek-chat")

            local = resolve_byok_config(base_url="http://localhost:11434/v1", model="qwen2.5:14b", environ={})
            self.assertEqual(local["key_source"], "local-endpoint")
            self.assertEqual(local["model"], "qwen2.5:14b")

            # Dry-run requires no API key
            dry = run_byok_pipeline(
                mode="draft",
                instruction="告诉 Alex 明天 15:00 后有空。",
                scene="sms",
                bundle_dir=ROOT / "examples" / "demo_replica",
                to="Alex",
                dry_run=True,
                environ={},
            )
            self.assertTrue(dry["ok"])
            self.assertTrue(dry["dry_run"])
            self.assertEqual(dry["attempts"], 0)
            self.assertEqual(len(dry["messages"]), 2)
            self.assertIn("Alex", dry["messages"][0]["content"])
            self.assertNotIn("Project-Helios", dry["messages"][0]["content"])

    def test_byok_openai_draft_auto_repairs_slop_and_cli_roundtrip(self) -> None:
        server, base_url, received = self._start_mock_server(
            [
                "值得注意的是，这**不是**普通排期，而是全面赋能协作。顺颂商祺！",
                "Alex，明早 10 点有冲突，15:00 后我有空，15:30 过一下细节行吗？",
            ],
            protocol="openai",
        )
        try:
            env = {
                "PYTHONPATH": str(ROOT / "src"),
                "REPLICA_API_KEY": "sk-mock-openai",
            }
            r = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "replica",
                    "draft",
                    "--bundle",
                    str(ROOT / "examples" / "demo_replica"),
                    "--scene",
                    "sms",
                    "--to",
                    "Alex",
                    "--base-url",
                    f"{base_url}/v1",
                    "--model",
                    "demo-model",
                    "--json",
                    "约明天 15:30 同步",
                ],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out = json.loads(r.stdout)
            self.assertTrue(out["ok"])
            self.assertEqual(out["attempts"], 2)
            self.assertIn("15:30", out["text"])
            self.assertEqual(len(received), 2)
            self.assertEqual(received[0]["path"], "/v1/chat/completions")
            self.assertEqual(received[0]["auth"], "Bearer sk-mock-openai")
            # Second request includes surgical repair guidance referencing flagged rules
            self.assertIn("Flagged Gate Findings", received[1]["body"]["messages"][-1]["content"])
        finally:
            server.shutdown()
            server.server_close()

    def test_byok_anthropic_rewrite_enforces_numeric_parity_and_privacy_fail_closed(self) -> None:
        server, base_url, received = self._start_mock_server(
            [
                "我们优化了缓存构建流程，速度提升了很多。",
                "加完清单校验后，冷构建排查从 40 分钟降到 6 分钟，脚本在 https://example.org/build-check。",
            ],
            protocol="anthropic",
        )
        try:
            source = "您好！值得注意的是，我们持续赋能构建闭环：冷构建排查耗时从 40 分钟降至 6 分钟，详情见 https://example.org/build-check。"
            res = run_byok_pipeline(
                mode="rewrite",
                instruction="改成简短直接的邮件口吻",
                scene="email",
                bundle_dir=ROOT / "examples" / "demo_replica",
                source_text=source,
                provider="anthropic",
                base_url=base_url,
                model="claude-sonnet-4-5",
                environ={"ANTHROPIC_API_KEY": "ak-mock-test"},
            )
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["attempts"], 2)
            self.assertIn("40", res["text"])
            self.assertIn("https://example.org/build-check", res["text"])
            self.assertEqual(received[0]["path"], "/v1/messages")
            self.assertEqual(received[0]["anthropic_key"], "ak-mock-test")
        finally:
            server.shutdown()
            server.server_close()

        # Privacy leak remains fail-closed and withholds text if model keeps leaking
        leak_res = run_byok_pipeline(
            mode="draft",
            instruction="同步下周安排",
            scene="sms",
            bundle_dir=ROOT / "examples" / "demo_replica",
            max_retries=1,
            caller=lambda _msgs, _cfg: "下周二把 Project-Helios 的压测发你。",
        )
        self.assertFalse(leak_res["ok"])
        self.assertTrue(leak_res["privacy_blocked"])
        self.assertEqual(leak_res["text"], "")

    def test_eml_corpus_ingestion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            eml = Path(td) / "sent_update.eml"
            eml.write_text(
                "From: sender@example.org\n"
                "To: peer@example.org\n"
                "Subject: Build check\n"
                "Content-Type: text/plain; charset=utf-8\n\n"
                "你好，昨天我们把发布前清单校验合并进主干了，冷构建排查从 40 分钟降到 6 分钟。\n",
                encoding="utf-8",
            )
            docs = load_corpus_documents(Path(td))
            self.assertEqual(len(docs), 1)
            self.assertEqual(docs[0]["register"], "email")
            self.assertIn("40 分钟降到 6 分钟", docs[0]["text"])


class V040FirstPrinciplesTests(unittest.TestCase):
    def test_l2_l3_profile_sealed_holdout_and_distill_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            corpus = Path(td) / "corpus"
            out = Path(td) / "bundle"
            corpus.mkdir()
            samples = [
                "其实昨天我们把清单校验合进主干了，实测冷构建排查从 40 分钟降到 6 分钟。你看 15:30 过一下细节行吗？",
                "另外接口超时的根因大概率是缓存键少了版本号，目前本地复现了 3 次。需要我先提个修复吗？",
                "其实这个方案前提是只读查询，如果写入并发上来，暂时还没验证吞吐边界。怎么说？",
                "不过旧脚本把错误码吃掉了，所以上周巡检没报警。今天先补上严格退出码行吗？",
                "另外 94.7% 那个数字仅在隔离测试集上实测过，线上样本分布还需要再观察两天。你看呢？",
                "其实两套配置合并后代码少了 30%，维护省心不少。目前 26 项单测全绿。",
            ]
            for idx, txt in enumerate(samples, 1):
                (corpus / f"doc_{idx}.md").write_text(txt + "\n", encoding="utf-8")

            res = compile_voice_kit(corpus, out, register="general", max_shots=3, bundle=True)
            self.assertTrue(res["holdout_active"])
            self.assertEqual(res["total_doc_count"], 6)
            self.assertEqual(res["holdout_doc_count"], 1)
            self.assertEqual(res["doc_count"], 5)

            holdout_data = json.loads((out / "holdout.json").read_text(encoding="utf-8"))
            self.assertTrue(holdout_data["active"])
            self.assertEqual(holdout_data["holdout_doc_count"], 1)
            self.assertIsInstance(holdout_data["holdout_profile"], dict)
            # Zero raw text leaked into holdout.json
            self.assertNotIn("冷构建排查", (out / "holdout.json").read_text(encoding="utf-8"))

            card_txt = (out / "voice-card.md").read_text(encoding="utf-8")
            self.assertIn("L2 Discourse Structure", card_txt)
            self.assertIn("Epistemic stance", card_txt)
            self.assertGreater(res["discourse_l2"]["question_sentence_pct"], 0.0)
            self.assertGreater(res["stance_l3"]["calibrated_hedges_per_1k"], 0.0)

            # Same profile distance is 0.0, very different prose has positive distance
            self.assertEqual(cadence_distance(holdout_data["holdout_profile"], holdout_data["holdout_profile"]), 0.0)
            dist = cadence_distance(profile_texts(["Short note."]), holdout_data["holdout_profile"])
            self.assertGreater(dist, 0.0)

            prompt = render_distill_prompt(out)
            self.assertIn("Delta Criterion", prompt)
            self.assertIn("DO NOT inspect holdout files", prompt)

    def test_arena_three_arm_eval_blind_ballot_and_exact_sign_test(self) -> None:
        def mock_caller(messages: list[dict[str, str]], _cfg: dict) -> str:
            sys_msg = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
            user_msg = messages[-1]["content"]
            if "Compiled Replica Scene Packet" in sys_msg:
                if "A1" in user_msg or "15:30" in user_msg:
                    return "Alex, 10:00 clashes tomorrow; free after 15:00. Cold build debug dropped from 40m to 6m. Does 15:30 work?"
                if "build-check" in user_msg:
                    return "Alex，清单校验后冷构建排查从 40 分钟降到 6 分钟，脚本见 https://example.org/build-check，本周五 18:00 前合入。"
                if "14:00" in user_msg:
                    return "Alex, next Tuesday 14:00 load test report will be ready; 0 regressions across 26 tests."
                return "Stage-2 runs in <50ms. It hits 0% FP on 24 docs, and 100% recall on 25 slop cases."
            if "skilled human editor" in sys_msg:
                # Generic humanizer drops metrics on purpose to verify fact_retention detection
                return "Hey, I cleaned up the build workflow and everything is much faster now."
            # Bare LLM emits AI slop + privacy leak
            return "您好！值得注意的是，我们全面赋能 Project-Helios 闭环体系，顺颂商祺！"

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "arena_out"
            res = run_arena(
                ROOT / "examples" / "arena_tasks.json",
                bundle_dir=ROOT / "examples" / "demo_replica",
                seed=42,
                out_dir=out_dir,
                caller=mock_caller,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["task_count"], 4)
            self.assertEqual(res["summary"]["replica"]["fact_retention_rate"], 1.0)
            self.assertEqual(res["summary"]["replica"]["privacy_safe_rate"], 1.0)
            self.assertEqual(res["summary"]["replica"]["slop_free_rate"], 1.0)
            self.assertLess(res["summary"]["generic_humanizer"]["fact_retention_rate"], 1.0)
            self.assertEqual(res["summary"]["bare_llm"]["privacy_safe_rate"], 0.0)
            self.assertIn("Replica 3-Arm Sealed Arena Report", format_arena_markdown(res))

            ballot_txt = (out_dir / "blind_ballot.md").read_text(encoding="utf-8")
            # Arm identities MUST NOT leak into blind ballot
            self.assertNotIn("bare_llm", ballot_txt)
            self.assertNotIn("generic_humanizer", ballot_txt)
            self.assertNotIn("Arm C", ballot_txt)

            # Decode blind votes where human picks Replica on all 4 tasks
            key_data = json.loads((out_dir / "blind_key.json").read_text(encoding="utf-8"))
            votes = {}
            for tid, mapping in key_data["key"].items():
                for lbl, arm in mapping.items():
                    if arm == "replica":
                        votes[tid] = lbl
            scored = score_blind_votes(votes, key_data)
            self.assertEqual(scored["wins"]["replica"], 4)
            self.assertEqual(scored["win_rates"]["replica"], 1.0)
            self.assertAlmostEqual(scored["sign_tests"]["replica_vs_bare_llm_p"], 0.125)

    def test_session_trace_mining_claude_and_codex_and_apply(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            sess_dir = tmp / "sessions"
            sess_dir.mkdir()
            bundle = tmp / ".replica"
            shutil.copytree(ROOT / "examples" / "demo_replica", bundle)

            # Claude Code format JSONL
            (sess_dir / "claude_session.jsonl").write_text(
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [{"type": "text", "text": "您好！我们持续赋能核心链路并统一收口输出，期待您的回复。"}],
                        },
                    },
                    ensure_ascii=False,
                )
                + "\n"
                + json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": "太书面了，AI味太重，别用「收口」和「赋能」，改成我平时轻松一点的口吻。",
                        },
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            # Codex CLI format JSONL
            (sess_dir / "codex_session.jsonl").write_text(
                json.dumps(
                    {
                        "type": "response_item",
                        "payload": {
                            "role": "assistant",
                            "content": [{"type": "output_text", "text": "We architected a groundbreaking platform achieving remarkable synergy."}],
                        },
                    }
                )
                + "\n"
                + json.dumps(
                    {
                        "type": "response_item",
                        "payload": {
                            "role": "user",
                            "content": [{"type": "input_text", "text": "This sounds like AI and too salesy. Don't use \"synergy\" and don't hype unshipped work."}],
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            mined = mine_session_corrections(sess_dir, bundle_dir=bundle, apply=True)
            self.assertEqual(mined["files_scanned"], 2)
            self.assertEqual(mined["corrections_found"], 2)
            self.assertEqual(mined["applied_critiques"], 2)
            self.assertIn("收口", mined["candidate_extra_banned"])
            self.assertIn("synergy", mined["candidate_extra_banned"])
            self.assertIn("Session-Trace Learning Report", format_session_learn_report(mined))
            self.assertEqual(len(load_critiques(bundle)), 2)

    def test_claude_code_post_tool_use_hook_blocks_privacy_and_ignores_code(self) -> None:
        hook_script = ROOT / "skills" / "replica" / "scripts" / "replica_hook.py"
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            shutil.copytree(ROOT / "examples" / "demo_replica", ws / ".replica")

            # 1) Regular .py source file MUST pass silently (exit 0, empty stdout)
            py_file = ws / "app.py"
            py_file.write_text('MSG = "Project-Helios 值得注意的是"\n', encoding="utf-8")
            r_py = subprocess.run(
                [sys.executable, str(hook_script)],
                input=json.dumps({"cwd": str(ws), "tool_input": {"file_path": str(py_file)}}),
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_py.returncode, 0)
            self.assertEqual(r_py.stdout.strip(), "")

            # 2) Outbound email draft with AI slop returns additionalContext guidance (exit 0)
            slop_email = ws / "email_draft.md"
            slop_email.write_text("值得注意的是，这**不是**普通升级，而是全面赋能闭环。\n", encoding="utf-8")
            r_slop = subprocess.run(
                [sys.executable, str(hook_script)],
                input=json.dumps({"cwd": str(ws), "tool_input": {"file_path": str(slop_email)}}),
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_slop.returncode, 0, r_slop.stderr)
            slop_out = json.loads(r_slop.stdout)
            self.assertIn("additionalContext", slop_out["hookSpecificOutput"])
            self.assertIn("plain-markdown-bold", slop_out["hookSpecificOutput"]["additionalContext"])

            # 3) Outbound email draft with privacy leak HARD BLOCKS fail-closed (exit 2 + redacted reason)
            leak_email = ws / "reply_alex.md"
            leak_email.write_text("下周二把 Project-Helios 的压测报告发你。\n", encoding="utf-8")
            r_leak = subprocess.run(
                [sys.executable, str(hook_script)],
                input=json.dumps({"cwd": str(ws), "tool_input": {"file_path": str(leak_email)}}),
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_leak.returncode, 2, r_leak.stdout + r_leak.stderr)
            leak_out = json.loads(r_leak.stdout)
            self.assertEqual(leak_out["decision"], "block")
            self.assertNotIn("Project-Helios", leak_out["reason"])

    def test_information_theoretic_taste_quantification_and_high_stakes_monotonicity(self) -> None:
        # Synthetic high-stakes job outreach 3-way progression
        raw_ai = (
            "您好！拜读贵司招聘深感共鸣。我长期深耕 AI Agent 领域，深度赋能核心链路收口，"
            "独立主导多套企业级中台落地，显著提升系统稳定性与核心竞争力。期待进一步交流，顺颂商祺！"
        )
        generic_humanizer = (
            "你好，看到你们招 AI 工程师，我平时在私有框架里搭了三道守卫拦截风险，"
            "也独立设计了一套自进化系统，技术栈比较匹配，方便聊聊吗？"
        )
        high_taste_replica = (
            "你好，看到你们在招远程全栈/AI 工程岗，自荐一下。"
            "之前在生产环境做过 Python/TypeScript Agent 与 RAG 向量检索，落地过 LLM 离线录制回放回归，"
            "也给开源项目合过 PR（如 SSH 终端销毁内存泄漏修复 #412、异步 MCP 评测阻塞修复 #109），"
            "代码在 https://github.com/example/demo 可直接看。请问团队目前主力做什么方向？合适的话可以细聊。"
        )

        # Simulated personal corpus where "收口" and "赋能" have 0 hits, while "落地" appears often
        personal_counts = {"收口": 0, "赋能": 0, "闭环": 0, "顺颂商祺": 0, "落地": 18}
        s_raw = score_information_taste(raw_ai, personal_term_counts=personal_counts, personal_corpus_chars=120000)
        s_hum = score_information_taste(generic_humanizer, personal_term_counts=personal_counts, personal_corpus_chars=120000)
        s_rep = score_information_taste(high_taste_replica, personal_term_counts=personal_counts, personal_corpus_chars=120000)

        # Strict mathematical ordering: High-Taste >> Generic Humanizer > Raw AI
        self.assertGreater(s_rep["taste_signal_index"], s_hum["taste_signal_index"])
        self.assertGreater(s_hum["taste_signal_index"], s_raw["taste_signal_index"])
        self.assertGreater(s_rep["signal_to_fluff_ratio"], s_hum["signal_to_fluff_ratio"])
        self.assertGreater(s_raw["personal_log_odds"]["foreign_surprisal_bits_per_100c"], 5.0)
        self.assertEqual(s_rep["personal_log_odds"]["foreign_surprisal_bits_per_100c"], 0.0)
        # Unanchored claim detector catches "三道守卫" & "独立设计了一套自进化系统" in generic humanizer
        self.assertGreaterEqual(len(s_hum["unanchored_claims"]), 1)
        self.assertEqual(len(s_rep["unanchored_claims"]), 0)

        # Personalized log-odds respects terms the author legitimately uses heavily
        lo_native = compute_personal_log_odds("我们把方案落地了。", personal_term_counts={"落地": 180}, personal_corpus_chars=100000)
        lo_foreign = compute_personal_log_odds("我们把链路收口了。", personal_term_counts={"收口": 0}, personal_corpus_chars=100000)
        self.assertLess(lo_native["total_surprisal_bits"], lo_foreign["total_surprisal_bits"])

        # Before -> After delta CLI roundtrip
        comp = compare_before_after_taste(raw_ai, high_taste_replica, personal_term_counts=personal_counts, personal_corpus_chars=120000)
        self.assertGreater(comp["delta"]["taste_signal_index"], 40.0)
        self.assertLess(comp["delta"]["foreign_surprisal_bits_per_100c"], -5.0)
        self.assertIn("Taste & Signal Index", format_taste_score_markdown(s_rep))

        r_cli = subprocess.run(
            [
                sys.executable,
                "-m",
                "replica",
                "score",
                "--text",
                high_taste_replica,
                "--before-text",
                generic_humanizer,
                "--json",
            ],
            cwd=str(ROOT),
            env={"PYTHONPATH": str(ROOT / "src")},
            capture_output=True,
            text=True,
        )
        self.assertEqual(r_cli.returncode, 0, r_cli.stdout + r_cli.stderr)
        cli_payload = json.loads(r_cli.stdout)
        self.assertGreater(cli_payload["delta"]["taste_signal_index"], 15.0)
        self.assertLess(cli_payload["delta"]["unanchored_claims"], 0)


if __name__ == "__main__":
    unittest.main()

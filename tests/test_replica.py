"""Unit and CLI tests for replica (stdlib unittest, zero external dependencies)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from replica.compiler import classify_register, compile_voice_kit, load_corpus_documents
from replica.linter import lint_text, load_linter_config, mask_protected_spans, verify_edit
from replica.observer import record_final, record_original, summarize_ledger
from replica.stylometry import format_markdown_report, parse_corpus_file, profile_texts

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
            "我们在系统交付阶段核对了接口契约、鉴权配置与状态恢复流程（均跑过离线验证）。\n"
            + ("这套验证脚本不依赖外部模型，每次提交前都会自动检查请求载荷与返回值结构。\n" * 6)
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


if __name__ == "__main__":
    unittest.main()

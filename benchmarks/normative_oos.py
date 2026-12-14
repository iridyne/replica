"""Out-of-sample retest of Replica v0.5 normative scoring (see docs/research/normative-goodness-oos-prereg.md).

Usage:
    PYTHONPATH=src python3 benchmarks/normative_oos.py sheets --out-dir <dir>   # export blind judge sheets
    PYTHONPATH=src python3 benchmarks/normative_oos.py report [--json]          # score + compare with judge labels
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from replica.information import score_information_taste
from replica.normative import build_blind_judge_prompts, exact_two_sided_sign_p, map_blind_vote_to_human_win, score_normative_goodness

HERE = Path(__file__).resolve().parent
REWRITES = HERE / "normative_oos_rewrites.json"
JUDGE = HERE / "normative_oos_judge.json"
STYLE_PREFIX = {"ats_xyz": "A", "rigorous_plain": "R", "concise_staff": "C"}


def build_pairs(rewrites_path: Path = REWRITES) -> dict[str, list[dict]]:
    data = json.loads(rewrites_path.read_text(encoding="utf-8"))
    sources = {s["id"]: s for s in data["sources"]}
    out: dict[str, list[dict]] = {}
    for style, items in data["rewrites"].items():
        prefix = STYLE_PREFIX[style]
        rows = []
        for n, it in enumerate(sorted(items, key=lambda x: x["id"]), start=1):
            src = sources[it["id"]]
            rows.append({
                "id": f"{prefix}{n:02d}",
                "source": src["id"],
                "lang": src["lang"],
                "regime": style,
                "human_gold": src["text"],
                "llm_counterfeit": it["text"],
            })
        out[style] = rows
    return out


def _det(text: str) -> tuple[float, float]:
    v04 = score_information_taste(re.sub(r"[*`]", "", text))["taste_signal_index"]
    v05 = score_normative_goodness(text)["normative_g_score"]
    return v04, v05


def report(rewrites_path: Path = REWRITES, judge_path: Path = JUDGE) -> dict:
    by_style = build_pairs(rewrites_path)
    judge = json.loads(judge_path.read_text(encoding="utf-8")) if judge_path.is_file() else {}
    styles_out = {}
    all_rows = []
    for style, pairs in by_style.items():
        jv = judge.get(style)
        fwd = {v["id"]: int(v["winner"]) for v in jv["forward_votes"]} if jv else {}
        rev = {v["id"]: int(v["winner"]) for v in jv["reverse_votes"]} if jv else {}
        rows = []
        for idx, p in enumerate(pairs):
            h04, h05 = _det(p["human_gold"])
            c04, c05 = _det(p["llm_counterfeit"])
            label = None
            if jv:
                hf = map_blind_vote_to_human_win(idx, fwd[p["id"]], reverse_order=False)
                hr = map_blind_vote_to_human_win(idx, rev[p["id"]], reverse_order=True)
                label = "human_better" if (hf and hr) else ("rewrite_better" if (not hf and not hr) else "unclear")
            rows.append({
                "id": p["id"], "source": p["source"], "lang": p["lang"], "style": style,
                "v04_human": h04, "v04_rewrite": c04,
                "v05_human": h05, "v05_rewrite": c05,
                "v04_says_human": h04 > c04, "v05_says_human": h05 > c05,
                "judge_label": label,
            })
        styles_out[style] = rows
        all_rows.extend(rows)

    def summarize(rows: list[dict]) -> dict:
        n = len(rows)
        s = {"n": n}
        for arm in ("v04", "v05"):
            w = sum(1 for r in rows if r[f"{arm}_says_human"])
            ties = sum(1 for r in rows if r[f"{arm}_human"] == r[f"{arm}_rewrite"])
            s[f"{arm}_human_win_rate"] = round(w / max(1, n), 4)
            s[f"{arm}_ties"] = ties
            s[f"{arm}_sign_p"] = exact_two_sided_sign_p(w, n - w - ties)
        labeled = [r for r in rows if r["judge_label"]]
        if labeled:
            hb = [r for r in labeled if r["judge_label"] == "human_better"]
            rb = [r for r in labeled if r["judge_label"] == "rewrite_better"]
            uc = [r for r in labeled if r["judge_label"] == "unclear"]
            s["judge_counts"] = {"human_better": len(hb), "rewrite_better": len(rb), "unclear": len(uc)}
            for arm in ("v04", "v05"):
                s[f"{arm}_recall_on_human_better"] = round(sum(r[f"{arm}_says_human"] for r in hb) / len(hb), 4) if hb else None
                s[f"{arm}_wrongly_prefers_human_on_rewrite_better"] = sum(r[f"{arm}_says_human"] for r in rb)
        return s

    return {
        "overall": summarize(all_rows),
        "by_style": {k: summarize(v) for k, v in styles_out.items()},
        "rows": all_rows,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_s = sub.add_parser("sheets")
    p_s.add_argument("--out-dir", type=Path, required=True)
    p_s.add_argument("--rewrites", type=Path, default=REWRITES)
    p_r = sub.add_parser("report")
    p_r.add_argument("--rewrites", type=Path, default=REWRITES)
    p_r.add_argument("--judge", type=Path, default=JUDGE)
    p_r.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "sheets":
        a.out_dir.mkdir(parents=True, exist_ok=True)
        for style, pairs in build_pairs(a.rewrites).items():
            for rev in (False, True):
                name = f"{style}_{'reverse' if rev else 'forward'}.txt"
                (a.out_dir / name).write_text(build_blind_judge_prompts(pairs, reverse_order=rev), encoding="utf-8")
        print(f"wrote 6 sheets to {a.out_dir}")
        return 0
    rep = report(a.rewrites, a.judge)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"overall": rep["overall"], "by_style": rep["by_style"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

"""Recompute published aggregates with Python's standard library."""
import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BEGIN, END = "<!-- results:start -->", "<!-- results:end -->"


def ratio(hits, total):
    if not 0 <= hits <= total or not total:
        raise ValueError("Invalid numerator or denominator.")
    return f"{hits / total * 100:.1f}%"


def wilson(hits, total):
    z = 1.959963984540054
    p = hits / total
    denominator = 1 + z * z / total
    middle = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return f"{100*(middle-half):.1f}%–{100*(middle+half):.1f}%"


def table(data):
    lines = ["| 样本与指标 | 分子 / 分母 | 结果 | 候选级 Wilson 95% 区间 |",
             "| --- | ---: | ---: | ---: |"]
    def row(title, hits, total, interval=False):
        lines.append(f"| {title} | {hits:,} / {total:,} | {ratio(hits,total)} | {wilson(hits,total) if interval else '—'} |")
    local = data["local_test"]["models"]
    for name in ("B", "B-cscd-ns"):
        m = local[name]
        row(f"CSCD-NS 全集 · {name} 编辑召回率", m["tp"], m["tp"] + m["fn"])
    for key, label in [("deepseek", "DeepSeek 全部"), ("both", "两模型共同")]:
        m = data["agreement"][key]
        row(f"CSCD-NS 双模型完整子集 · {label}建议精确率", m["hit"], m["proposed"], True)
    clean = data["clean_controls"]
    row("独立短稿 · 本地无错句误改率", clean["local_changed"], clean["clean_sentences"])
    row("独立短稿 · DeepSeek 无错句误改率", clean["deepseek_changed"], clean["clean_sentences"])
    dev = data["parser_development"]
    row("开发集 · 严格解析候选召回率", dev["strict_hits"], dev["gold"])
    row("开发集 · 宽松解析候选召回率", dev["lenient_hits"], dev["gold"])
    h = data["holdout"]["three_votes"]
    row("新闻注错留出集 · 三路一致建议精确率", h["hit"], h["proposed"], True)
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="check the table in the published document")
    args = parser.parse_args()
    data = json.loads((ROOT / "counts.json").read_text(encoding="utf-8"))
    result = table(data)
    print(result)
    if args.check:
        doc = (ROOT / "README.md").read_text(encoding="utf-8")
        if doc.split(BEGIN, 1)[1].split(END, 1)[0].strip() != result:
            raise SystemExit("Published table and counts.json differ.")

# -*- coding: utf-8 -*-
"""风格保真度审计：检查生成文本是否符合江南/烽火戏诸侯的语料统计指标。

用法:
    python audit_style.py --author jiangnan  draft.md [more.txt ...]
    python audit_style.py --author fenghuo   draft.md

指标区间来自全文统计（龙族1-4共220万字 / 剑来1245万字），
详见各 skill 的 references/corpus-notes.md。
硬性项(FAIL)违反即风格穿帮；节奏项(WARN)在文本 >=1500 字时才可靠。

退出码: 有 FAIL 时为 1，否则 0。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HAN = "一-鿿"

# 对话动词: X道"…" / X说"…"
DAO_RE = re.compile(rf'[{HAN}]{{0,4}}道[：:，,]?\s*[“"「]')
SHUO_RE = re.compile(rf'[{HAN}]{{1,3}}地?说[：:，,]?\s*[“"「]')
QUOTE_RE = re.compile(r'[“「]')
METAPHOR_RE = re.compile(r"像是|仿佛|似的")
SENT_SPLIT = re.compile(r"[。！？…]+")

# AI味防控项（非语料统计，通用于两位作者）
# 句内破折号: 恰好两个U+2014，排除"————"式场景分隔线
EMDASH_RE = re.compile(r"(?<!—)——(?!—)")
# "不是X，(而)是Y" 对仗句式（排除引号/顿号等，避免跨句误报）
BUSHI_RE = re.compile(r"""不是[^，。！？、；：“”‘’'"「」\n]{1,20}[，,]\s*而?是""")
EMDASH_MAX_PER_WAN = 25.0   # ≈2.5/千字；江南原著约10-20/万字
BUSHI_MAX = 1               # 每篇至多1处

FENGHUO_MODERN_WORDS = [
    "逻辑", "信息", "效率", "数据", "心理", "状态", "情绪",
    "分钟", "小时", "秒钟", "公里", "系统", "压力",
]

# 自嘲/口语标记：《龙与少年游》6篇采样 6/6 命中，随笔模式下缺席即失格
COLLOQUIAL_RE = re.compile(
    r"我靠|妈的|他妈|见鬼|混蛋|嘿嘿|干笑|扯淡|拉倒|尼玛|傻|烂|"
    r"说实话|其实也未必|反正|我这种|像我这样|愚钝|没出息|不争气"
)

# 区间: (下限, 上限, 语料实测值)  密度类单位=次/万字
PROFILES = {
    "jiangnan": {
        "exclaim": (20, 60, 40.7),
        "question": (25, 65, 47.0),
        "ellipsis": (8, 35, 19.6),
        "metaphor": (4, 20, 10.9),
        "sent_mean": (18, 42, 29.9),
        "para_median": (25, 90, 51),
        "ultrashort_max": (None, 18.0, 9.5),   # 超短段占比%上限
    },
    # 随笔模式：对标《龙与少年游》（江南随笔精选，2002-2014）。
    # 注意：本档区间来自 6 篇结构化文体测量，非全文逐字统计，置信度低于小说档，
    # 区间因此放宽。核心差异是破折号——龙族小说仅 0.7/万字，随笔 10-30/万字。
    "jiangnan_essay": {
        "exclaim": (12, 55, 30),
        "question": (2, 50, 18),
        "ellipsis": (6, 45, 20),
        "emdash_band": (5, 55, 22),
        "metaphor": (3, 20, 10.9),
        "sent_mean": (15, 48, 30),
        "para_median": (25, 160, 90),
        "ultrashort_band": (5, 32, 17),
    },
    "fenghuo": {
        "exclaim": (0, 20, 8.9),
        "question": (15, 50, 32.7),
        "ellipsis": (0, 12, 3.9),
        "sent_mean": (28, 60, 43.5),
        "para_median": (18, 60, 34),
        "ultrashort_min": (6.0, None, 16.5),   # 超短段占比%下限
    },
}

MIN_RELIABLE_CHARS = 1500


def metrics(text: str) -> dict:
    n = len(re.sub(r"\s", "", text)) or 1
    per_wan = lambda c: round(c / n * 10000, 1)
    sents = [s for s in SENT_SPLIT.split(text) if 2 < len(s.strip()) < 500]
    slens = sorted(len(s.strip()) for s in sents) or [0]
    paras = [p.strip() for p in text.splitlines() if len(p.strip()) > 1]
    plens = sorted(len(p) for p in paras) or [0]
    ultra = sum(1 for x in plens if x <= 15)
    return {
        "chars": n,
        "exclaim": per_wan(text.count("！")),
        "question": per_wan(text.count("？")),
        "ellipsis": per_wan(text.count("……")),
        "metaphor": per_wan(len(METAPHOR_RE.findall(text))),
        "emdash": per_wan(len(EMDASH_RE.findall(text))),
        "bushi": len(BUSHI_RE.findall(text)),
        "colloquial": len(COLLOQUIAL_RE.findall(text)),
        "sent_mean": round(sum(slens) / len(slens), 1),
        "para_median": plens[len(plens) // 2],
        "ultrashort_pct": round(ultra / len(plens) * 100, 1) if paras else 0.0,
        "dao_hits": DAO_RE.findall(text),
        "shuo_hits": SHUO_RE.findall(text),
        "quotes": len(QUOTE_RE.findall(text)),
    }


def judge(author: str, m: dict, mode: str = "novel") -> tuple[list[str], list[str]]:
    """返回 (fails, warns)。mode: novel(小说体，默认) | essay(随笔体，仅江南)"""
    fails, warns = [], []
    essay = (author == "jiangnan" and mode == "essay")
    p = PROFILES["jiangnan_essay" if essay else author]

    if author == "jiangnan":
        if m["dao_hits"]:
            uniq = sorted(set(m["dao_hits"]))[:8]
            fails.append(f"出现'道'系对话动词 {len(m['dao_hits'])} 处（江南全书仅4次）: {uniq}")
    else:
        if m["shuo_hits"]:
            uniq = sorted(set(m["shuo_hits"]))[:8]
            fails.append(f"出现'人名+说'式对话动词 {len(m['shuo_hits'])} 处（剑来几乎为0）: {uniq}")
        if m["quotes"] >= 6 and not m["dao_hits"]:
            fails.append("有对话但完全没有'X道'体系动词——烽火味的底线")

    reliable = m["chars"] >= MIN_RELIABLE_CHARS
    tag = "" if reliable else "（文本过短，仅供参考）"

    def band(key: str, label: str, val: float) -> None:
        lo, hi, ref = p[key]
        if lo is not None and val < lo:
            warns.append(f"{label}={val} 偏低（语料≈{ref}，建议≥{lo}）{tag}")
        elif hi is not None and val > hi:
            warns.append(f"{label}={val} 偏高（语料≈{ref}，建议≤{hi}）{tag}")

    band("exclaim", "感叹号/万字", m["exclaim"])
    band("question", "问号/万字", m["question"])
    band("ellipsis", "省略号/万字", m["ellipsis"])
    if author == "jiangnan":
        band("metaphor", "比喻标记(像是/仿佛/似的)/万字", m["metaphor"])
    band("sent_mean", "平均句长", m["sent_mean"])
    band("para_median", "段落长度中位数", m["para_median"])

    if essay:
        band("ultrashort_band", "超短段(≤15字)占比%", m["ultrashort_pct"])
        band("emdash_band", "破折号/万字", m["emdash"])
        # 随笔体的人格底线：6 篇采样全部有自嘲/口语，全部有引语
        if m["colloquial"] == 0:
            warns.append(
                "零自嘲/零口语标记——《龙与少年游》6/6 篇都有（见鬼的火鸡、我嘞个去、"
                "这样他妈的…）。通篇正襟危坐是最像江南又最不是江南的失败模式")
        if m["quotes"] == 0:
            warns.append("零引语——江南随笔仍靠对话推进（《浮屠》对话约占四成），别写成独白")
    elif author == "jiangnan":
        _, hi, ref = p["ultrashort_max"]
        if m["ultrashort_pct"] > hi:
            warns.append(
                f"超短段(≤15字)占比={m['ultrashort_pct']}% 偏高（语料≈{ref}%）"
                f"——江南的断句是低频重锤，不是常态{tag}")
    else:
        lo, _, ref = p["ultrashort_min"]
        if m["ultrashort_pct"] < lo:
            warns.append(
                f"超短段(≤15字)占比={m['ultrashort_pct']}% 偏低（语料≈{ref}%）"
                f"——短段是烽火的常态呼吸{tag}")

    # AI味防控项（通用，非语料统计——经验阈值）
    # 随笔体的破折号已由 emdash_band 按《龙与少年游》区间判定，此处不重复告警
    if not essay and m["emdash"] > EMDASH_MAX_PER_WAN:
        warns.append(
            f"句内破折号={m['emdash']}/万字 偏高（AI高频特征，建议≤{EMDASH_MAX_PER_WAN:.0f}"
            f"≈2.5/千字；江南原著约10-20）——还原成句号/逗号，别拿破折号当懒人连接符")
    if m["bushi"] > BUSHI_MAX:
        warns.append(
            f"'不是X而是Y'句式 {m['bushi']} 处（建议≤{BUSHI_MAX}，AI最爱的对仗结构，连用即出戏；"
            f"改'要的不是A，是B'或正面陈述）")

    return fails, warns


def strip_afterword(text: str) -> str:
    """剥离章末'作者的话'——那是作者对读者说话，不参与小说文风统计。"""
    for mark in ("**作者的话", "作者的话：", "作者的话:"):
        idx = text.find(mark)
        if idx > 0:
            return text[:idx]
    return text


def audit(path: Path, author: str, mode: str = "novel") -> bool:
    text = strip_afterword(path.read_text(encoding="utf-8", errors="ignore"))
    m = metrics(text)
    fails, warns = judge(author, m, mode)

    if author == "fenghuo":
        joined = path.read_text(encoding="utf-8", errors="ignore")
        hits = {w: joined.count(w) for w in FENGHUO_MODERN_WORDS if w in joined}
        if hits:
            warns.append(f"疑似现代词汇（人工复核）: {hits}")

    print(f"\n== {path} ==  ({m['chars']}字)")
    print(f"  感叹号{m['exclaim']}/万 问号{m['question']}/万 省略号{m['ellipsis']}/万 "
          f"句长均值{m['sent_mean']} 段落中位{m['para_median']} 超短段{m['ultrashort_pct']}%")
    label = "随笔体" if (author == "jiangnan" and mode == "essay") else "小说体"
    print(f"  破折号{m['emdash']}/万 不是而是{m['bushi']}处 自嘲口语{m['colloquial']}处 [{label}]")
    for f_ in fails:
        print(f"  [FAIL] {f_}")
    for w in warns:
        print(f"  [WARN] {w}")
    if not fails and not warns:
        print("  [PASS] 全部指标在语料区间内")
    return not fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--author", required=True, choices=["jiangnan", "fenghuo"])
    ap.add_argument("--mode", default="novel", choices=["novel", "essay"],
                    help="novel=小说体（默认）；essay=随笔体，对标《龙与少年游》，仅江南可用")
    ap.add_argument("paths", nargs="+", type=Path)
    args = ap.parse_args()
    if args.mode == "essay" and args.author != "jiangnan":
        print("--mode essay 目前只校准了江南（《龙与少年游》），烽火无随笔语料", file=sys.stderr)
        return 2
    ok = True
    for path in args.paths:
        if not path.exists():
            print(f"文件不存在: {path}", file=sys.stderr)
            ok = False
            continue
        ok = audit(path, args.author, args.mode) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

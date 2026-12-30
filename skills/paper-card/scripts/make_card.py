#!/usr/bin/env python3
"""paper-card skill 脚本：把一段学习材料整理成 Markdown 学习卡片草稿。

用法：
    python make_card.py notes.txt --title "信息论入门" --out cards/信息论.md
    cat notes.txt | python make_card.py - --title "临时笔记"

只依赖 Python 标准库；同一输入总是得到同一输出，方便课堂演示与复核。
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

# ---------------------------------------------------------------------------
# 文本切分与停用词
# ---------------------------------------------------------------------------

_SENT_SPLIT = re.compile(r"[。！？!?；;…]+|\n+")
_CJK_RUN = re.compile(r"[\u4e00-\u9fff]+")
_EN_WORD = re.compile(r"[A-Za-z][A-Za-z\-']*")
_DIGIT = re.compile(r"\d")

_STOP_CHARS = set(
    "的了和是在我你他她它们这那就也都很更最着过与及或被把让使对向从于以为而但并且则若即之"
    "其此该各每某所者啊吗呢吧呀哦嗯个种些么怎什哪谁还又再才只把给跟比"
)

_STOP_BIGRAMS = {
    "我们", "你们", "他们", "她们", "它们", "自己", "这个", "那个", "这些", "那些",
    "这样", "那样", "什么", "怎么", "如何", "为什么", "一个", "一种", "一些", "一样",
    "一下", "一直", "一般", "可以", "能够", "需要", "应该", "必须", "可能", "已经",
    "正在", "因为", "所以", "因此", "由于", "于是", "如果", "虽然", "但是", "可是",
    "然而", "不过", "只是", "而是", "并且", "而且", "或者", "还是", "以及", "同时",
    "然后", "最后", "首先", "其次", "另外", "此外", "总之", "例如", "比如", "其中",
    "关于", "对于", "根据", "按照", "通过", "随着", "为了", "除了", "没有", "不是",
    "就是", "还有", "只有", "只要", "无论", "即使", "非常", "十分", "比较", "更加",
    "进行", "实现", "得到", "获得", "具有", "存在", "出现", "产生", "成为", "作为",
    "认为", "表示", "指出", "说明", "表明", "发现", "提出", "告诉", "方面", "情况",
    "问题", "时候", "过程", "方式", "方法", "部分", "内容", "特点", "作用", "影响",
    "意义", "关系", "发展", "变化", "提高", "增加", "减少", "使用", "利用", "研究",
    "分析", "学习", "工作", "生活", "人们", "大家", "东西", "事情", "发生", "支持",
}

_EN_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "had", "not", "but", "you", "your", "they", "their", "them", "will", "can",
    "could", "would", "should", "into", "about", "than", "then", "there", "here",
    "when", "where", "which", "what", "who", "how", "why", "all", "any", "each",
    "more", "most", "some", "such", "only", "also", "been", "being", "its", "it", "is",
    "of", "to", "in", "on", "at", "by", "as", "an", "or", "be", "do", "if", "so", "we",
    "he", "she", "his", "her", "our", "us", "no", "yes", "up", "out", "off", "too",
}


def read_text(path: str, encoding: str | None = None) -> str:
    """读取文件或标准输入（'-'）。未指定编码时依次尝试 UTF-8、GB18030。"""
    if path == "-":
        return sys.stdin.read()
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到文件：{path}")
    if p.is_dir():
        raise IsADirectoryError(f"这是目录而不是文件：{path}")
    if encoding:
        return p.read_text(encoding=encoding)
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]


def count_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _is_noise(term: str) -> bool:
    return term in _STOP_BIGRAMS or any(ch in _STOP_CHARS for ch in term)


# ---------------------------------------------------------------------------
# 关键词：英文按词；中文 bigram 滑窗 + 三元组提升
# ---------------------------------------------------------------------------

def tokenize(text: str) -> list[str]:
    terms: list[str] = []
    for word in _EN_WORD.findall(text):
        w = word.lower().strip("-'")
        if len(w) >= 2 and w not in _EN_STOP:
            terms.append(w)
    terms.extend(_cjk_terms(_CJK_RUN.findall(text)))
    return terms


def _cjk_terms(runs: list[str]) -> list[str]:
    """中文词项：bigram 滑窗 + 3/4 字词提升。

    长词优先：若某个 4 字组（再是 3 字组）在全文出现 ≥2 次，且频次达到其两个
    子串中较小者的 70%，就把它当作完整词保留，并从它的所有更短子串计数中扣除。
    这样“监督学习”“信息熵”不会被拆成“监督学”“息熵”之类的碎片。
    """
    counts: dict[int, Counter[str]] = {2: Counter(), 3: Counter(), 4: Counter()}
    for seg in runs:
        for n in (2, 3, 4):
            for i in range(len(seg) - n + 1):
                g = seg[i : i + n]
                if _is_noise(g):
                    continue
                if n == 2 and _DIGIT.search(g):
                    continue
                counts[n][g] += 1

    promoted: list[str] = []
    for n in (4, 3):
        for g, c in list(counts[n].items()):
            if c < 2:
                continue
            left = counts[n - 1].get(g[:-1], 0)
            right = counts[n - 1].get(g[1:], 0)
            if left and right and c >= 0.7 * min(left, right):
                promoted.extend([g] * c)
                for k in range(2, n):
                    for i in range(n - k + 1):
                        counts[k][g[i : i + k]] -= c

    terms = list(promoted)
    for bg, c in counts[2].items():
        if c > 0:
            terms.extend([bg] * c)
    return terms


def keywords(text: str, top_n: int = 8) -> list[tuple[str, int]]:
    counter = Counter(tokenize(text))
    min_count = 2 if sum(counter.values()) >= 30 else 1
    items = [(w, c) for w, c in counter.items() if c >= min_count]
    items.sort(key=lambda kv: (-kv[1], kv[0]))
    return items[:top_n]


# ---------------------------------------------------------------------------
# 摘要、概念与结论抽取
# ---------------------------------------------------------------------------

_DEF_RE = re.compile(
    r"^(?:其中|因此|所以|此外|另外|同时|但是|然而|而且|这里|所谓|在[^，。]{0,12}[，,])?\s*"
    r"(?P<term>[^，。；：！？,;:!?\s]{2,14}?)"
    r"(?:是指|指的是|被看作是|可以被看作|被看作|可以看作|定义为|称为|叫做|意味着|表示(?!着)"
    r"|是|指(?!出|向|导|定|数|标|挥))"
    r"(?P<rest>.{4,})$"
)

_QUESTION_HINT = ("是什么", "什么是", "为什么", "如何", "怎样", "吗")


def is_question(s: str) -> bool:
    """判断是否为疑问句；疑问句不作为概括句或关键结论。"""
    return s.rstrip().endswith(("？", "?")) or any(w in s for w in _QUESTION_HINT)


def find_definitions(sentences: list[str]) -> list[tuple[str, str]]:
    """找出“X 是……”式的定义句，返回 [(术语, 原句)]。"""
    results: list[tuple[str, str]] = []
    seen: set[str] = set()
    for s in sentences:
        m = _DEF_RE.match(s)
        if not m:
            continue
        term, rest = m.group("term").strip(), m.group("rest").strip()
        if not term or term in seen or len(rest) < 4:
            continue
        if any(ch in _STOP_CHARS for ch in term) or term in _STOP_BIGRAMS:
            continue
        seen.add(term)
        results.append((term, s))
    return results


def score_sentences(sentences: list[str], top_kws: list[tuple[str, int]]) -> list[float]:
    """按“关键词权重 / 句长平方根 + 位置加成”给句子打分。"""
    n = len(sentences)
    scores: list[float] = []
    for i, s in enumerate(sentences):
        if is_question(s) or len(s) < 8:
            scores.append(-1.0)
            continue
        weight = sum(w for kw, w in top_kws if kw in s)
        score = weight / ((len(s) ** 0.5) + 4.0)
        if i == 0:
            score += 0.6
        if i == n - 1:
            score += 0.4
        scores.append(score)
    return scores


def _shorten(s: str, limit: int) -> str:
    s = s.strip().rstrip("。！？；!?;")
    return s if len(s) <= limit else s[: limit - 1] + "…"


def pick_summary(sentences: list[str], scores: list[float]) -> str:
    if not sentences:
        return "（素材中未明确给出）"
    best = max(range(len(sentences)), key=lambda i: (scores[i], -i))
    return _shorten(sentences[best], 80)


def _snippet(sentence: str, kw: str, width: int = 30) -> str:
    """截取关键词附近的一小段原文作为释义，前后用省略号标示。"""
    idx = sentence.find(kw)
    if idx < 0:
        return _shorten(sentence, 60)
    start = max(0, idx - 12)
    end = min(len(sentence), idx + len(kw) + width - 12)
    frag = sentence[start:end].strip()
    return ("…" if start > 0 else "") + frag + ("…" if end < len(sentence) else "")


def pick_concepts(
    sentences: list[str],
    shown: set[int],
    top_kws: list[tuple[str, int]],
    limit: int = 4,
) -> list[tuple[str, str]]:
    """核心概念：优先用定义句，不足时用高频关键词 + 关键词附近原文补齐。"""
    concepts: list[tuple[str, str]] = []
    for term, s in find_definitions(sentences):
        if len(concepts) >= limit:
            break
        idx = sentences.index(s)
        if idx in shown:  # 已经是概括句，避免重复
            continue
        concepts.append((term, _shorten(s, 72)))
        shown.add(idx)

    for kw, _ in top_kws:
        if len(concepts) >= limit:
            break
        if any(kw in term or term in kw for term, _ in concepts):
            continue
        candidates = [i for i, s in enumerate(sentences) if kw in s and i not in shown]
        if not candidates:
            continue
        i = min(candidates, key=lambda j: len(sentences[j]))
        concepts.append((kw, _snippet(sentences[i], kw)))
        shown.add(i)
    return concepts


def pick_points(
    sentences: list[str],
    scores: list[float],
    shown: set[int],
    limit: int = 4,
) -> list[str]:
    """关键结论：取分数最高且未使用的句子，按原文顺序输出。"""
    ranked = sorted(
        (i for i in range(len(sentences)) if i not in shown and scores[i] > 0),
        key=lambda i: (scores[i], -i),
        reverse=True,
    )
    picked = sorted(ranked[:limit])
    return [_shorten(sentences[i], 90) for i in picked]


def build_questions(concepts: list[tuple[str, str]]) -> list[str]:
    terms = [t for t, _ in concepts]
    qs: list[str] = []
    if terms:
        qs.append(f"请用自己的话解释「{terms[0]}」，并说明它在材料中的作用。")
    if len(terms) >= 2:
        qs.append(f"「{terms[0]}」与「{terms[1]}」之间有什么联系或区别？请结合原文说明。")
    if len(terms) >= 3:
        qs.append(f"如果去掉「{terms[2]}」这一概念，材料中的论述会缺少什么？请举一个例子。")
    qs.append("用两三句话概括材料想解决的核心问题，以及作者给出的回答。")
    return qs[:4]


# ---------------------------------------------------------------------------
# 可读性与卡片渲染
# ---------------------------------------------------------------------------

def readability(text: str) -> tuple[int, str]:
    sents = split_sentences(text)
    if not sents:
        return 0, "无内容"
    lengths = [count_chars(s) for s in sents]
    avg_len = sum(lengths) / len(lengths)
    long_ratio = sum(1 for n in lengths if n >= 40) / len(lengths)
    score = int(max(0, min(100, round(100 - max(0.0, avg_len - 18) * 1.3 - long_ratio * 25))))
    if score >= 75:
        return score, "易读"
    if score >= 50:
        return score, "中等"
    return score, "较难"


def build_card(text: str, title: str, source: str, top_n: int = 8, points_n: int = 4) -> str:
    """生成完整 Markdown 卡片。"""
    sentences = split_sentences(text)
    top_kws = keywords(text, top_n=top_n)
    scores = score_sentences(sentences, top_kws)
    summary = pick_summary(sentences, scores)

    shown: set[int] = set()
    if sentences:
        best_idx = max(range(len(sentences)), key=lambda i: (scores[i], -i))
        shown.add(best_idx)
    concepts = pick_concepts(sentences, shown, top_kws)
    points = pick_points(sentences, scores, shown, limit=points_n)
    questions = build_questions(concepts)
    r_score, r_level = readability(text)

    chars = count_chars(text)
    minutes = max(1, round(chars / 300))

    lines: list[str] = [
        f"# 学习卡片：{title}",
        "",
        f"> 来源：{source} ｜ 字数：{chars} ｜ 预计阅读：{minutes} 分钟",
        "",
        "## 一句话概括",
        summary,
        "",
        "## 核心概念",
    ]
    if concepts:
        lines += [f"- **{term}**：{desc}" for term, desc in concepts]
    else:
        lines.append("- （素材中未明确给出）")

    lines += ["", "## 关键结论"]
    if points:
        lines += [f"{i}. {p}" for i, p in enumerate(points, 1)]
    else:
        lines.append("1. （素材中未明确给出）")

    lines += ["", "## 关键词", " ".join(f"`{w}`" for w, _ in top_kws) or "（未提取到关键词）"]

    lines += ["", "## 自测题"]
    lines += [f"{i}. {q}" for i, q in enumerate(questions, 1)]
    lines += [
        "",
        "## 我的疑问",
        "- [ ] （阅读时没懂的地方，留给使用者补充）",
        "",
        "## 复核信息",
        f"- 句子数：{len(sentences)} ｜ 可读性：{r_score}/100（{r_level}）",
        "- 由 paper-card skill 生成；以上内容均为原文抽取的确定性草稿，请对照原文核验。",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 命令行入口
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="make_card.py",
        description="把一段学习材料整理成 Markdown 学习卡片草稿（paper-card skill）",
    )
    parser.add_argument("input", help="材料文件路径；用 '-' 表示从标准输入读取")
    parser.add_argument("--title", default="", help="卡片标题（默认取文件名）")
    parser.add_argument("--out", metavar="PATH", help="把卡片写入指定 Markdown 文件")
    parser.add_argument("--top", type=int, default=8, help="关键词数量（默认 8）")
    parser.add_argument("--points", type=int, default=4, help="关键结论条数（默认 4）")
    parser.add_argument("--encoding", default=None, help="强制指定文件编码")
    args = parser.parse_args(argv)

    if args.top < 1 or args.points < 1:
        print("错误：--top 和 --points 必须为正整数", file=sys.stderr)
        return 2
    try:
        text = read_text(args.input, args.encoding)
    except (FileNotFoundError, IsADirectoryError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    if len(text.strip()) < 50:
        print("错误：素材少于 50 字，无法生成有效卡片，请补充内容", file=sys.stderr)
        return 2

    title = args.title or ("临时笔记" if args.input == "-" else Path(args.input).stem)
    source = "用户粘贴" if args.input == "-" else Path(args.input).name
    card = build_card(text, title=title, source=source, top_n=args.top, points_n=args.points)

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(card, encoding="utf-8")
        print(f"已写入卡片：{out}", file=sys.stderr)
    else:
        print(card)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

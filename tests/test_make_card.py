"""对 make_card.py 的单元测试。运行：python -m unittest discover -s tests -v"""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "paper-card" / "scripts" / "make_card.py"
SAMPLE_PATH = ROOT / "examples" / "sample-note.txt"

spec = importlib.util.spec_from_file_location("make_card", SCRIPT)
assert spec and spec.loader
make_card = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_card)

SAMPLE = SAMPLE_PATH.read_text(encoding="utf-8")


class TestMakeCard(unittest.TestCase):
    def test_split_sentences(self) -> None:
        self.assertEqual(make_card.split_sentences("甲。乙！丙？"), ["甲", "乙", "丙"])

    def test_keywords_detect_domain_terms(self) -> None:
        kws = [w for w, _ in make_card.keywords(SAMPLE, top_n=10)]
        self.assertTrue(any(w in kws for w in ("监督", "模型", "数据", "学习")), kws)

    def test_definition_sentence_detected(self) -> None:
        defs = make_card.find_definitions(["数据压缩是信息论最直接的应用。"])
        self.assertEqual(defs[0][0], "数据压缩")

    def test_zhichu_is_not_a_definition(self) -> None:
        defs = make_card.find_definitions(["香农指出，只要速率低于信道容量就能可靠传输。"])
        self.assertEqual(defs, [])

    def test_question_sentences_excluded_from_points(self) -> None:
        sents = ["模型是什么？", "模型是从数据中学习到的映射关系。", "训练数据通常包含标签。"]
        scores = make_card.score_sentences(sents, make_card.keywords("模型 训练数据 标签"))
        self.assertLess(scores[0], 0)
        self.assertGreater(scores[1], 0)

    def test_build_card_contains_all_sections(self) -> None:
        card = make_card.build_card(SAMPLE, title="机器学习入门", source="sample-note.txt")
        for heading in ("## 一句话概括", "## 核心概念", "## 关键结论", "## 关键词", "## 自测题", "## 复核信息"):
            self.assertIn(heading, card)
        self.assertIn("机器学习入门", card)

    def test_card_is_deterministic(self) -> None:
        a = make_card.build_card(SAMPLE, title="T", source="s")
        b = make_card.build_card(SAMPLE, title="T", source="s")
        self.assertEqual(a, b)

    def test_cli_rejects_short_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "short.txt"
            p.write_text("太短了。", encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                code = make_card.main([str(p)])
        self.assertEqual(code, 2)
        self.assertIn("少于 50 字", err.getvalue())

    def test_cli_writes_output_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "out" / "card.md"
            err = io.StringIO()
            with redirect_stderr(err):
                code = make_card.main([str(SAMPLE_PATH), "--title", "测试", "--out", str(out_path)])
            self.assertEqual(code, 0)
            self.assertTrue(out_path.exists())
            self.assertIn("# 学习卡片：测试", out_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

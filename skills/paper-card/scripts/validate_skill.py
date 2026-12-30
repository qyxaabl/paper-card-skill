#!/usr/bin/env python3
"""validate_skill.py —— 校验 paper-card 技能包是否符合 Agent Skill 规范。

用法：
    python scripts/validate_skill.py            # 校验本技能目录
    python scripts/validate_skill.py <技能目录>  # 校验指定目录

检查项：SKILL.md 存在、YAML frontmatter 合法、name/description 约束、
目录名与 name 一致、正文长度、脚本可编译、references 链接可达。
退出码：0 全部通过；1 存在失败项。
"""

from __future__ import annotations

import py_compile
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\((\.[^)]+)\)")


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    """解析 `---` 包裹的简单 key: value frontmatter，返回 (字段, 正文)。"""
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    fields: dict[str, str] = {}
    for line in parts[1].strip().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return None, text
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"').strip("'")
    return fields, parts[2].lstrip("\n")


def validate(skill_dir: Path) -> list[tuple[bool, str]]:
    results: list[tuple[bool, str]] = []

    def check(ok: bool, msg: str) -> None:
        results.append((bool(ok), msg))

    skill_md = skill_dir / "SKILL.md"
    check(skill_md.is_file(), "SKILL.md 存在")
    if not skill_md.is_file():
        return results

    text = skill_md.read_text(encoding="utf-8")
    fields, body = parse_frontmatter(text)
    check(fields is not None, "SKILL.md 含合法 YAML frontmatter（以 --- 包裹）")
    if fields is None:
        return results

    name = fields.get("name", "")
    desc = fields.get("description", "")
    check(bool(name), "frontmatter 含 name")
    check(bool(NAME_RE.match(name)), f"name 仅含小写字母/数字/连字符：{name!r}")
    check(len(name) <= 64, f"name 长度 ≤ 64（当前 {len(name)}）")
    check(name == skill_dir.name, f"name 与目录名一致（{name!r} == {skill_dir.name!r}）")

    check(bool(desc), "frontmatter 含 description")
    check(20 <= len(desc) <= 1024, f"description 长度在 20-1024 之间（当前 {len(desc)}）")
    check("使用" in desc or "use" in desc.lower(), "description 说明了何时使用（触发场景）")

    body_lines = [l for l in body.splitlines()]
    check(len(body_lines) <= 500, f"SKILL.md 正文不超过 500 行（当前 {len(body_lines)}）")

    scripts_dir = skill_dir / "scripts"
    check(scripts_dir.is_dir(), "scripts/ 目录存在")
    py_files = sorted(scripts_dir.glob("*.py")) if scripts_dir.is_dir() else []
    check(bool(py_files), f"scripts/ 下至少有 1 个 Python 脚本（当前 {len(py_files)}）")
    for py in py_files:
        try:
            py_compile.compile(str(py), doraise=True)
            check(True, f"脚本可编译：scripts/{py.name}")
        except py_compile.PyCompileError as exc:
            check(False, f"脚本编译失败：scripts/{py.name} —— {exc.msg}")

    # 正文中引用的相对链接（references / scripts）必须真实存在
    missing = [
        link
        for link in LINK_RE.findall(body)
        if not (skill_dir / link).exists() and not link.startswith("http")
    ]
    check(not missing, f"正文中的相对链接均可访问（缺失：{missing or '无'}）")

    return results


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    skill_dir = Path(args[0]) if args else Path(__file__).resolve().parents[1]
    print(f"校验技能目录：{skill_dir}")
    results = validate(skill_dir)
    failed = 0
    for ok, msg in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {msg}")
        failed += 0 if ok else 1
    print(f"\n共 {len(results)} 项检查，通过 {len(results) - failed} 项，失败 {failed} 项。")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

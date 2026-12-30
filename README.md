# paper-card · 学习卡片生成技能（Agent Skill）

一个可以直接放进 AI 编程助手（Claude Code / Codex / WorkBuddy 等支持 Agent Skills 的工具）的**技能包**：
把论文、教材、课件或读书笔记整理成一页式学习卡片，含摘要、核心概念、关键结论、关键词、自测题和疑问清单。

> 信息科学与技术大作业 · 第 2 项：做一个 Skill 并放到 GitHub 上

## 这个仓库里有什么

```text
.
├── README.md
├── LICENSE                                  MIT
├── .github/workflows/validate.yml           推送后自动校验技能结构 + 冒烟测试
├── examples/
│   ├── sample-note.txt                      示例材料（机器学习笔记）
│   └── example-card.md                      由本技能生成的示例卡片
├── tests/
│   └── test_make_card.py                    对脚本核心逻辑的 9 条单元测试
└── skills/
    └── paper-card/
        ├── SKILL.md                         技能入口：何时用、怎么用、输出格式
        ├── scripts/
        │   ├── make_card.py                 生成卡片草稿（零依赖，可单独当 CLI 用）
        │   └── validate_skill.py            校验技能包是否符合规范
        └── references/
            ├── card-template.md             每个字段的写作要求与素材不足时的处理
            └── rubric.md                    满分 12 分的交付质量评分表
```

设计遵循 Agent Skills 的**渐进披露**原则：`SKILL.md` 保持简短（约 100 行），只放路由与流程；
细节规范放在 `references/`，需要时再读；确定性逻辑交给 `scripts/` 中的脚本执行。

## 快速体验（不用装进任何工具）

```bash
# 用示例材料直接生成一张卡片（产物即 examples/example-card.md）
python skills/paper-card/scripts/make_card.py examples/sample-note.txt \
    --title "机器学习入门" --out cards/机器学习入门.md

# 从标准输入
cat notes.txt | python skills/paper-card/scripts/make_card.py - --title "课堂笔记"

# 校验技能包
python skills/paper-card/scripts/validate_skill.py

# 跑单元测试
python -m unittest discover -s tests -v
```

生成的卡片示例（摘自 [examples/example-card.md](examples/example-card.md)）：

```markdown
# 学习卡片：机器学习入门

> 来源：sample-note.txt ｜ 字数：349 ｜ 预计阅读：1 分钟

## 一句话概括
训练数据中的每个样本都带有标签，模型通过学习输入与标签之间的映射关系，来预测新样本的结果

## 核心概念
- **机器学习**：机器学习是人工智能的重要分支
- **监督学习**：监督学习是最常见的学习方式
- **模型**：评估模型时，不能只看准确率
- **数据**：…督学习面对的是没有标签的数据

## 关键结论
1. 分类和回归是两类基本的监督学习任务：分类预测离散的类别，回归预测连续的数值
2. ...

## 关键词
`模型` `数据` `样本` `监督学习` `预测` `分类` `回归` `拟合`

## 自测题
1. 请用自己的话解释「机器学习」，并说明它在材料中的作用。
2. 「机器学习」与「监督学习」之间有什么联系或区别？请结合原文说明。
...
```

> 脚本给的是**确定性草稿**：句子、概念解释都直接摘自原文，不做改写。装进 AI 助手后，
> 助手会在草稿基础上完成“一句话概括”“自测题”等需要语言理解的润色，并按 `references/rubric.md` 自检。

## 安装到 AI 助手

把 `skills/paper-card/` 整个目录复制到你所使用工具的 skills 目录即可（各工具路径以其官方文档为准）：

| 工具 | 常见位置 |
| --- | --- |
| Claude Code | `~/.claude/skills/paper-card/` |
| Codex CLI | `~/.codex/skills/paper-card/` |
| WorkBuddy | `~/.workbuddy/skills/paper-card/` |
| 项目内共享 | `<项目>/.agents/skills/paper-card/` |

安装后，直接对助手说：

> 帮我把 `demo.txt` 整理成学习卡片，重点突出核心概念。

助手会根据 `description` 自动命中本技能，按 `SKILL.md` 的流程先跑脚本、再润色、最后按模板交付。

## 发布到 GitHub

```bash
cd 2-skill
git init -b main
git add .
git commit -m "feat: add paper-card skill v1.0.0"
# 方式一：已安装 GitHub CLI
gh repo create paper-card-skill --public --source=. --push
# 方式二：先在网页建空仓库，再绑定远程
git remote add origin https://github.com/<你的用户名>/paper-card-skill.git
git push -u origin main
```

推送后 GitHub Actions 会自动运行 `validate_skill.py` 与一次冒烟测试。

## 校验与维护

```bash
python skills/paper-card/scripts/validate_skill.py   # 15 项结构检查
python -m unittest discover -s tests -v              # 9 条脚本单元测试
```

校验项（共 15 项）：`SKILL.md` 存在、frontmatter 合法、`name` 仅小写字母数字连字符且与目录名一致、
`description` 长度 20–1024 且说明触发场景、正文不超过 500 行、脚本可编译、正文相对链接全部可达。

修改技能时记住三条：

1. **先改 `description`**：它决定助手会不会在正确的时候想起这个技能，要写清楚“做什么 + 什么时候用”。
2. **流程写步骤不写口号**：`SKILL.md` 里每一条都应该是可以照着做的动作。
3. **能算的交给脚本**：字频、分句这类确定性计算放 `scripts/`，模型只负责判断与润色，结果更稳定。

## 已知局限

- 脚本是抽取式的：概括句、概念解释直接来自原文，不会改写语言；需要模型二次润色。
- 中文关键词在无分词库时使用二元组 + 三元组提升，专有名词仍可能被切碎。
- 仅支持纯文本 / Markdown；PDF、图片需先转成文本再使用。

## License

[MIT](LICENSE)

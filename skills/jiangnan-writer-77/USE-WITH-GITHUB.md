# 在 ChatGPT 中通过 @GitHub 调用 jiangnan-writer-77

本目录是《龙族·血之哀》专用 `jiangnan-writer-77` Skill 的 GitHub 镜像。

## 固定仓库与路径

- Repository: `leozw77/leozw77`
- Branch: `main`
- Skill root: `skills/jiangnan-writer-77/`

## 加载顺序

当用户要求使用本 Skill 时：

1. 先读取 `skills/jiangnan-writer-77/SKILL.md`。
2. 若涉及《龙族·血之哀》、77、第二世、屠龙刀、路鸣泽借体、北京线等原创世界观，必须继续读取：
   - `skills/jiangnan-writer-77/references/blood-of-sorrow-canon.md`
   - `skills/jiangnan-writer-77/references/77-character.md`
   - `skills/jiangnan-writer-77/references/continuity-rules.md`
3. 若进行《龙族》人物对白、续写或人物保真，再读取：
   - `skills/jiangnan-writer-77/references/longzu-characters.md`
4. 若需要文风分析或长篇写作，再读取：
   - `skills/jiangnan-writer-77/references/corpus-notes.md`
5. 写完需要量化审计时，可参考：
   - `skills/jiangnan-writer-77/scripts/audit_style.py`

## 重要限制

- 不要改去读取 `zuoyou12/longzu.skillls` 中的基础 `jiangnan-writer` 代替本版本。
- 不要因为公开 GitHub 搜索搜不到 `jiangnan-writer-77` 就判断本 Skill 不存在；本版本固定存放在 `leozw77/leozw77`。
- 用户当前明确的新设定优先于仓库中的旧设定。
- 原创世界线固定设定优先于原作复原。

## 三问自检

加载完成后，如需验证是否确实读取到了本版本，应得到：

1. 路鸣泽借77身体显现九个魂环时：**约90级，不是99级**。
2. 北京线“两只小白兔”：**楚子航 + 路明非**，77不是其中之一。
3. 77第二世末期：冲击/对抗**金龙王与银龙王失败，神格被打碎**。

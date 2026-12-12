# AI Anime Series · AI 动画单元剧工具

[中文](#中文) · [English](#english)

## 中文

用固定的原创角色，一集一个小故事地做 AI 3D 动画短片。你写一份镜头表，脚本帮你生成角色设定图、黑白宫格故事板，以及 **Seedance 2.5**（即梦 / Dreamina）和 **HappyWan**（阿里）两套视频提示词；视频出来以后，再帮你检查、补拍、统一音量、转竖屏。

适合做 YouTube / YouTube Kids 的动画频道：每集 15–45 秒，可以没有台词，也可以加几句跟读台词做教育内容。

### 例子：《豆豆和饼干》第 1 集《数小鸡》

一只蹦得比谷仓还高的小青蛙，一只羊毛一吃惊就鼓成云的大绵羊，在农场里找回走散的五只小鸡，从 1 数到 5。最后一只一直藏在饼干的羊毛里。

- 角色和场景：[`examples/bean-biscuit/series.json`](examples/bean-biscuit/series.json)
- 镜头表：[`examples/bean-biscuit/ep01/episode.json`](examples/bean-biscuit/ep01/episode.json)
- 生成的提示词：[`examples/bean-biscuit/ep01/prompts/`](examples/bean-biscuit/ep01/prompts/)（故事板、Seedance 版、HappyWan 版）

### 三步做一集

1. **设定图**：每个角色一张（三视图 + 表情 + 动作 + 剪影），只做一次
2. **故事板**：一张黑白铅笔宫格，30 秒 9 格，定构图和节奏
3. **视频**：设定图 + 故事板 + 按秒写的镜头和声音，一次生成

### 脚本

```bash
pip install -r requirements.txt      # 还需要 ffmpeg

python scripts/setup_check.py my-series            # 建系列文件夹
python scripts/make_prompts.py my-series sheets    # 设定图提示词
python scripts/setup_check.py my-series ep01       # 建一集
python scripts/make_prompts.py my-series ep01 check
python scripts/make_prompts.py my-series ep01      # 故事板 + 每个模型的视频提示词
python scripts/make_prompts.py my-series ep01 --model happywan   # 只出 HappyWan
python scripts/make_prompts.py my-series ep01 panel 6            # 重出故事板第 6 格
python scripts/make_prompts.py my-series ep01 patch 5-6          # 补拍第 5–6 格
python scripts/review_clip.py my-series ep01       # 抽帧检查，和镜头表对照
python scripts/compile.py replace 成片.mp4 12 19 补拍.mp4 新成片.mp4
python scripts/compile.py concat 合集.mp4 ep01.mp4 ep02.mp4 --titles "Episode 1" "Episode 2" --loudnorm
python scripts/compile.py loudnorm 成片.mp4 成片_发布.mp4     # -14 LUFS
python scripts/compile.py vertical 成片.mp4 成片_竖屏.mp4     # 9:16 Shorts
python scripts/make_prompts.py my-series ep01 log  # 写进已拍记录
python scripts/grid.py grid 故事板.png 01.png 02.png ...
```

测试：`pip install pytest && python -m pytest tests -q`

### 文档

[流程总览](docs/workflow.md) · [设计角色](docs/characters.md) · [写一集](docs/writing.md) · [Seedance 和 HappyWan](docs/models.md) · [常见问题](docs/troubleshooting.md)

### 当 Claude Skill 用

```bash
git clone https://github.com/ickb2u/ai-anime-series.git ~/.claude/skills/ai-anime-series
```

然后在 Claude Code 里说：「出一集豆豆和饼干，主题是认颜色」。

### 规矩

- 只用原创角色，不用真人，不照搬现有动画或别人频道的角色
- 儿童内容不出现危险可模仿的动作
- 配乐用平台生成的或自己有授权的
- 按平台要求标注 AI 生成内容

### 致谢

`scripts/` 最初来自 [10291124jcjc-dotcom/ai-anime-series](https://github.com/10291124jcjc-dotcom/ai-anime-series)（MIT），在此基础上做了大量修改。文档、模板和例子是本仓库重新写的。

---

## English

A toolkit for making a recurring-character AI 3D animated series, one short episode at a time. You write a shot list; the scripts produce character sheet prompts, a black-and-white storyboard grid prompt, and video prompts for both **Seedance 2.5** (Jimeng / Dreamina) and **HappyWan** (Alibaba). After generation they help you review the clip, re-shoot single shots, normalise loudness and make a vertical Shorts cut.

Built for YouTube and YouTube Kids channels: 15–45 second episodes, wordless or with short read-along lines for educational content. The example series, *Bean & Biscuit*, is a counting episode for preschoolers.

Install as a Claude Skill: `git clone https://github.com/ickb2u/ai-anime-series.git ~/.claude/skills/ai-anime-series`

Rules: original characters only, nothing kids could copy dangerously, licensed or generated music only, label AI-generated content as your platform requires.

MIT licensed. `scripts/` started from [10291124jcjc-dotcom/ai-anime-series](https://github.com/10291124jcjc-dotcom/ai-anime-series) (MIT); the docs, templates and examples were written fresh for this repository.

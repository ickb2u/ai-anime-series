---
name: ai-anime-series
description: 原创角色的 AI 3D 动画单元剧（适合 YouTube Kids 学龄前频道）。用户设计一组原创角色后，每集给一个主题，写出 15–45 秒的镜头表，自动生成角色设定图、黑白宫格故事板，以及 Seedance 2.5（即梦 / Dreamina）和 HappyWan（阿里）两套视频提示词；用户生成视频后，检查成片、补拍单个镜头、做响度标准化和竖屏 Shorts、记录已拍内容。用户说「出一集」「做一个动画系列 / 动画号」「故事板」「分镜」「Seedance / HappyWan 提示词」「补拍某个镜头」时使用。Make an original-character AI animated series episode by episode, with prompts for Seedance and HappyWan.
---

# AI 动画单元剧

你的工作是写和检查；图片和视频由用户在平台上生成。和用户说中文，给用户复制的提示词前后不加解释。

`S/` 指本 Skill 的 `scripts/`，`SERIES` 指用户的系列文件夹。各步骤的细节在 `docs/`，需要时读对应那一篇，不必一次全读。

## 底线

- 只做原创角色：不用真人和名人，不做现有动画、品牌、别人频道的角色，也不把几个知名角色拼在一起。用户要求照搬时说明原因，给原创替代方案。
- 儿童内容：不出现受伤、恐怖、欺负人，不让角色做小朋友能模仿的危险动作。
- 配乐用平台生成的或用户有授权的，不帮用户找商用歌曲。提醒用户发布时按平台要求标注 AI 生成内容。
- 视频一律先低清试，满意再升清晰度。

## 建系列（只做一次）

1. `python S/setup_check.py SERIES` 建文件夹和模板。
2. 用户给一句设想就照着补全；没有设想就给 3 组角色方案让他挑。按 `docs/characters.md` 检查：轮廓和主色分得开、每个角色一个能反复用的本事、一个固定小物件、一句话性格。写进 `series.json`，`models` 默认 `["seedance", "happywan"]`。
3. `python S/make_prompts.py SERIES sheets`，把设定图提示词给用户。
4. 用户把挑好的图放进 `refs/` 后，用 Read 一张张看：三视图是不是同一个角色、有没有多余肢体、颜色和小物件是否和 `look` 一致。有问题就指出来让他重出。

## 每一集

1. 读 `SERIES/log.md`，避开已经用过的地点、目标、本事用法和结尾。用户没给主题就出 3 个一句话点子（地点 + 目标 + 用到的本事 + 结尾）。
2. 定时长：15 / 30（默认）/ 45 秒（只有 HappyWan 能一次出）/ 1 分钟（分两段）。按 `docs/writing.md` 写镜头表：一个地点、一个镜头一件事、本事至少用一次、结尾有反转；教育类把知识点放进推动剧情的那一步，台词写在 `line`。
3. 镜头表先用表格给用户看（镜头、秒数、画面、声音、台词），他同意后写进 `SERIES/epNN/episode.json`（`python S/setup_check.py SERIES epNN` 会先放好模板），然后跑 `python S/make_prompts.py SERIES epNN check`。
4. `python S/make_prompts.py SERIES epNN` 生成故事板提示词和每个模型的视频提示词。把故事板提示词和对应模型的视频提示词发给用户，每份第一行写了在哪生成、参考图按什么顺序传、时长和清晰度。两个模型的区别见 `docs/models.md`。
5. 故事板某一格画错：`make_prompts.py SERIES epNN panel 6` 出单格提示词，`grid.py split` 切开原图、换掉那一格、`grid.py grid` 拼回去。
6. 用户把视频放进 `epNN/clips/` 后跑 `python S/review_clip.py SERIES epNN`，用 Read 看 `epNN/review/` 的抽帧图：角色是否变样、是否照故事板、动作有没有断、有没有文字。脚本会列出该切换却没切换的时间点，告诉用户哪些要紧、哪些可以不管。
7. 返工只做坏掉的部分：改 `episode.json` 那一格（总秒数不变），`make_prompts.py SERIES epNN patch 5-6` 出补拍提示词，生成后 `compile.py replace` 换进去。牵动结尾的改动就整集重出。
8. 收尾：多段的用 `compile.py concat` 拼起来；`compile.py loudnorm` 统一音量；要发 Shorts 就 `compile.py vertical`；`make_prompts.py SERIES epNN log` 写进记录。几集拼合集用 `compile.py concat ... --titles`。

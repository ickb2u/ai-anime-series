# 流程总览

一部系列 = 一个文件夹（下面叫 `SERIES`）。角色只设计一次，之后每集只写一个 `episode.json`。

```
SERIES/
├── series.json        角色、群体配角、场景、画风、用哪些视频模型
├── refs/              角色和场景设定图（文件名和 series.json 里的 ref 一致）
├── prompts/           设定图提示词
├── log.md             已拍记录，写新一集前先看，避免重复
└── ep01/
    ├── episode.json   这一集的镜头表
    ├── 故事板.png      黑白分镜
    ├── prompts/       故事板提示词 + 每个视频模型一份视频提示词
    ├── clips/         下载回来的视频
    └── review/        抽帧检查图
```

## 一次性：建系列

| 步骤 | 命令 / 动作 | 产出 |
| --- | --- | --- |
| 建文件夹 | `python scripts/setup_check.py SERIES` | 文件夹、`series.json` 模板、`log.md` |
| 设计角色 | 填 `series.json`（见 [characters.md](characters.md)） | 角色文字设定 |
| 设定图提示词 | `python scripts/make_prompts.py SERIES sheets` | `prompts/设定_*.txt` |
| 出设定图 | 在图像工具里生成，挑一张存进 `refs/` | `refs/*.png` |

## 每一集

| 步骤 | 命令 / 动作 | 产出 |
| --- | --- | --- |
| 建这一集 | `python scripts/setup_check.py SERIES ep02` | `ep02/episode.json` 模板 |
| 写镜头表 | 填 `episode.json`（见 [writing.md](writing.md)） | 镜头、秒数、声音、台词 |
| 检查 | `make_prompts.py SERIES ep02 check` | 秒数、参考图数量都对得上 |
| 出提示词 | `make_prompts.py SERIES ep02` | `1_故事板.txt`、`2_视频_seedance.txt`、`2_视频_happywan.txt` |
| 出故事板 | 图像工具 + 设定图做参考 | `ep02/故事板.png` |
| 出视频 | Seedance 或 HappyWan（见 [models.md](models.md)），先低清 | `ep02/clips/*.mp4` |
| 检查成片 | `review_clip.py SERIES ep02` | 抽帧图 + 和镜头表对照 |
| 返工 | `make_prompts.py SERIES ep02 patch 5-6` → `compile.py replace` | 只重做坏掉的几秒 |
| 收尾 | `compile.py loudnorm`、`compile.py vertical`、`make_prompts.py SERIES ep02 log` | 成片、竖屏版、记录 |

出问题先看 [troubleshooting.md](troubleshooting.md)。

# 优化路线图

## 第 1 轮（已完成，本补丁）

- 修 bug：`compile.py replace` 从 0 秒开始会崩溃；补拍比原段短时成片悄悄变短、后面音画错位（现在定格补齐，总时长不变）；`panel` / `patch` 越界直接抛 IndexError；倒序区间（6-5）被接受
- 校验：JSON 语法错给出行列号；缺字段、重复 id、秒数对不上、段数超限都给中文提示；`check` 子命令只检查不写文件
- `make_prompts.py ... log`：从 `episode.json` 的 `log` 自动写 `log.md`，重复跑只更新那一行
- `review_clip.py`：把实际切换点和镜头表预期切换点对照，指出哪几格可能没拍出来
- `compile.py`：`loudnorm`（-14 LUFS）、`vertical`（9:16 Shorts，模糊背景或裁切）、`--loudnorm` 选项
- 18 个回归测试 + GitHub Actions（Linux / Windows / macOS × Python 3.9 / 3.12）

## 第 2 轮（已完成）

- 原仓库 CC BY-NC 的部分（文档、模板、例子、SKILL.md、README、演示素材）全部删掉重写，整个仓库改为 MIT
- 视频模型做成可配置：Seedance 2.5 和 HappyWan 各出一份提示词，按各自的单段上限（30 / 45 秒）和参考图上限检查
- 镜头支持 `line`（台词），系列支持 `safety`（儿童内容要求）、`image_tool`
- 新例子《豆豆和饼干》：学龄前数数

## 第 3 轮：面向 YouTube（英文观众）

- `series.json` 加 `"lang": "en"`：提示词整套出英文版（Dreamina 国际版）
- 发布包：标题、描述、标签、章节时间点，按 YouTube Kids / 「为儿童打造」规则写
- 缩略图：从成片自动挑表情最夸张的帧，加大字标题
- 片头 logo、片尾订阅卡，合集自动加章节

## 第 4 轮：自动化

- HappyWan 走阿里云百炼 API 直接生成（异步任务）、自动下载到 clips/、自动跑检查
- 一键流水线：`run.py SERIES ep02` 串起 check → prompts → review → compile → log

## 第 5 轮：内容质量

- 点子库和去重：按 log.md 统计地点 / 能力 / 结尾的使用次数，提醒审美疲劳
- 用视觉模型检查抽帧：角色是否变样、有没有乱码字

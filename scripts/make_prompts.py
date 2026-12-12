# -*- coding: utf-8 -*-
"""series.json + episode.json → 可以直接复制进生成平台的提示词。

用法：
  python make_prompts.py SERIES sheets              角色 / 群体角色 / 场景设定图提示词 → SERIES/prompts/
  python make_prompts.py SERIES ep01                故事板 + 每个视频模型一份视频提示词 → SERIES/ep01/prompts/
  python make_prompts.py SERIES ep01 panel 6        只重出故事板第 6 格（多段的加 --part B）
  python make_prompts.py SERIES ep01 patch 5-6      只补拍第 5–6 格的短视频（多段的加 --part B）
  python make_prompts.py SERIES ep01 check          只检查 series.json + episode.json，不写文件
  python make_prompts.py SERIES ep01 log            把 episode.json 的 log 写进 SERIES/log.md（重复跑只更新那一行）

  任何命令都可以加 --model seedance|happywan，只出这一个模型的提示词；
  不加时按 series.json 的 "models"（默认 ["seedance"]）。

视频模型的差别都在 MODELS 里：单段最长秒数、参考图上限、提示词里怎么引用参考图、在哪生成。
参考图上限可以用环境变量改：SEEDANCE_MAX_REFS、HAPPYWAN_MAX_REFS（平台限制常变，以平台当前说明为准）。
"""
import json
import math
import os
import sys

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8")


def _env_int(*names, default):
    for n in names:
        if os.environ.get(n):
            return int(os.environ[n])
    return default


MODELS = {
    "seedance": {
        "label": "Seedance 2.5",
        "where": "即梦 / Dreamina｜视频生成｜Seedance 2.5 全能参考",
        "attach": "框选画布节点",
        "max_seg": 30,
        "min_seg": 4,
        "int_dur": False,
        "max_refs": _env_int("SEEDANCE_MAX_REFS", "JIMENG_MAX_REFS", default=9),
        "tok": "@图{n}",
        "res": "先 480p 试，满意再超清",
    },
    "happywan": {
        "label": "HappyWan",
        "where": "HappyWan 网页版或阿里云百炼（模型 happywan / 更快的 happywan-prime）｜参考生视频",
        "attach": "按这个顺序上传参考图",
        "max_seg": 45,
        "min_seg": 2,
        "int_dur": True,          # 百炼里时长只能填 2–45 的整数
        "max_refs": _env_int("HAPPYWAN_MAX_REFS", default=50),
        "tok": "图{n}",
        "res": "先 480p 试，满意再 720p / 1080p",
    },
}
DEFAULT_MODELS = ["seedance"]
CUT = "==================== 复制下面全部 ===================="
GRIDS = {4: (2, 2), 6: (2, 3), 8: (2, 4), 9: (3, 3), 10: (2, 5), 12: (3, 4)}
CN_NUM = {4: "四", 6: "六", 8: "八", 9: "九", 10: "十", 12: "十二"}
TAGS = "ABCDEFGH"
_warned = set()


def warn(msg):
    """同一条提醒只说一次。"""
    if msg not in _warned:
        _warned.add(msg)
        print(msg)


def load(path):
    if not os.path.exists(path):
        sys.exit(f"找不到 {path}。先运行 python setup_check.py 建好文件夹和模板")
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except json.JSONDecodeError as ex:
        sys.exit(f"{path} 不是合法的 JSON：第 {ex.lineno} 行第 {ex.colno} 列附近，{ex.msg}"
                 "（常见原因：最后一项后面多了逗号、用了中文引号）")


def fmt(x):
    return ("%.1f" % x).rstrip("0").rstrip(".")


def grid_of(n):
    if n in GRIDS:
        return GRIDS[n]
    cols = math.ceil(math.sqrt(n))
    return math.ceil(n / cols), cols


def grid_name(n):
    return f"{CN_NUM[n]}宫格" if n in CN_NUM else f"{n} 格"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")
    print("写好了：" + path)


def pop_opt(args, name):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            sys.exit(f"{name} 后面要跟一个值")
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return None


def models_for(s, override):
    names = [override] if override else (s.get("models") or DEFAULT_MODELS)
    bad = [m for m in names if m not in MODELS]
    if bad:
        sys.exit(f"不认识的视频模型 {bad}，可选：{'、'.join(MODELS)}")
    return names


# ---------- 校验 ----------

def validate_series(s):
    errs = []
    for kind in ("characters", "groups", "scenes"):
        items = s.get(kind, [])
        if not isinstance(items, list):
            errs.append(f"series.json 的 {kind} 应该是列表")
            continue
        seen = set()
        for i, x in enumerate(items, 1):
            for key in ("id", "name", "look") + (("ref",) if kind == "characters" else ()):
                if not str(x.get(key, "")).strip():
                    errs.append(f"series.json {kind} 第 {i} 个缺少 {key}")
            if x.get("id") in seen:
                errs.append(f"series.json {kind} 里 id「{x.get('id')}」重复了")
            seen.add(x.get("id"))
    if not s.get("characters"):
        errs.append("series.json 里还没有角色（characters）")
    if errs:
        sys.exit("series.json 有问题：\n  - " + "\n  - ".join(errs))


def validate_episode(e):
    errs = []
    if not isinstance(e.get("duration"), (int, float)) or e["duration"] <= 0:
        errs.append("duration 要写成正数秒数，比如 30")
    parts = e.get("parts")
    if not isinstance(parts, list) or not parts:
        errs.append("parts 里没有镜头")
        parts = []
    if len(parts) > len(TAGS):
        errs.append(f"最多 {len(TAGS)} 段，现在 {len(parts)} 段")
    if not e.get("cast"):
        errs.append("cast 里至少写一个出场角色的 id")
    for k, p in enumerate(parts):
        tag = TAGS[k] if k < len(TAGS) else str(k + 1)
        shots = p.get("shots") if isinstance(p, dict) else None
        if not shots:
            errs.append(f"第 {tag} 段没有 shots")
            continue
        for i, sh in enumerate(shots, 1):
            if not isinstance(sh.get("dur"), (int, float)):
                errs.append(f"第 {tag} 段镜头 {i} 的 dur 要写成数字")
            if not str(sh.get("desc", "")).strip():
                errs.append(f"第 {tag} 段镜头 {i} 没有 desc（画面）")
            if not str(sh.get("sfx", "")).strip():
                warn(f"提醒：第 {tag} 段镜头 {i} 没写 sfx（声音），模型会自己配，效果不可控")
    if errs:
        sys.exit("episode.json 有问题：\n  - " + "\n  - ".join(errs))


def check_parts(e, models):
    """检查秒数；返回这集能用的模型（单段超过某个模型上限的，跳过那个模型）。"""
    validate_episode(e)
    parts = e["parts"]
    per = e["duration"] / len(parts)
    usable = []
    for m in models:
        cfg = MODELS[m]
        if per > cfg["max_seg"] + 0.01:
            warn(f"提醒：每段 {fmt(per)} 秒，超过 {cfg['label']} 一次最多 {cfg['max_seg']} 秒，这集不出 {m} 的视频提示词")
            continue
        if cfg["int_dur"] and abs(per - round(per)) > 0.01:
            warn(f"提醒：{cfg['label']} 的时长只能是整数秒，现在每段 {fmt(per)} 秒，生成时取 {round(per)} 秒")
        usable.append(m)
    if not usable:
        longest = max(MODELS[m]["max_seg"] for m in models)
        sys.exit(f"每段 {fmt(per)} 秒，所有选中的模型都放不下（最长 {longest} 秒），要拆成 "
                 f"{math.ceil(e['duration'] / longest)} 段或更多（parts 里加一段）")
    for k, p in enumerate(parts):
        tag = TAGS[k]
        total = sum(sh["dur"] for sh in p["shots"])
        if abs(total - per) > 0.01:
            sys.exit(f"第 {tag} 段镜头加起来 {fmt(total)} 秒，应该是 {fmt(per)} 秒（总时长 {fmt(e['duration'])} ÷ {len(parts)} 段），"
                     f"差 {fmt(per - total)} 秒")
        for i, sh in enumerate(p["shots"], 1):
            if sh["dur"] < 2:
                sys.exit(f"第 {tag} 段镜头 {i} 只有 {fmt(sh['dur'])} 秒，至少 2 秒，不然动作做不完、画面会碎")
            if sh["dur"] > 5:
                warn(f"提醒：第 {tag} 段镜头 {i} 有 {fmt(sh['dur'])} 秒，没台词的动作戏超过 5 秒容易拖")
        n = len(p["shots"])
        if n not in GRIDS:
            warn(f"提醒：第 {tag} 段 {n} 个镜头排不成整齐的宫格，建议 6 或 9 个")
    return usable


# ---------- 设定图 ----------

def image_head(s, extra):
    return f"【{s.get('image_tool', '图片生成（即梦 / Dreamina 或任意图像模型）')}｜{extra}】"


def sheets(series_dir, s):
    out = os.path.join(series_dir, "prompts")
    for c in s.get("characters", []):
        exp = c.get("expressions") or ["笑", "吃惊", "生气", "难过", "得意", "害羞"]
        pos = c.get("poses") or ["站", "跑", "跳", "抱着东西"]
        body = (f"一张角色设定稿，只画同一个角色：上排是全身正面、侧面、背面三视图；"
                f"中排是 {len(exp)} 个表情特写（{'、'.join(exp)}）；下排是 {len(pos)} 个动作（{'、'.join(pos)}）"
                f"和一个纯黑剪影。版面整齐，左上角标注名字「{c['name']}」。\n"
                f"角色外形：{c['look']}。\n{s.get('sheet_style', '')}")
        head = image_head(s, f"比例 1:1 或 16:9｜一次出 4 张选最好的 1 张｜保存为 {c['ref']}")
        write(os.path.join(out, f"设定_{c['name']}.txt"), f"{head}\n{CUT}\n\n{body}")
    for g in s.get("groups", []):
        if not g.get("ref"):
            continue
        body = (f"一张群体角色设定稿：{g['look']}。画 5 个不同动作的个体，外形统一，"
                f"版面整齐，左上角标注「{g['name']}」。\n{s.get('sheet_style', '')}")
        head = image_head(s, f"比例 1:1 或 16:9｜一次出 4 张选 1 张｜保存为 {g['ref']}")
        write(os.path.join(out, f"设定_{g['name']}.txt"), f"{head}\n{CUT}\n\n{body}")
    for sc in s.get("scenes", []):
        if not sc.get("ref"):
            continue
        body = (f"一张场景设定图，画面里没有任何角色：{sc['name']}，{sc['look']}。白天，广角全景。"
                f"{s.get('style', '')}不要出现文字。")
        head = image_head(s, f"比例 {s.get('ratio', '16:9')}｜一次出 4 张选 1 张｜保存为 {sc['ref']}")
        write(os.path.join(out, f"场景_{sc['name']}.txt"), f"{head}\n{CUT}\n\n{body}")


# ---------- 一集 ----------

def pick(items, ids, what):
    by = {x["id"]: x for x in items}
    miss = [i for i in ids if i not in by]
    if miss:
        sys.exit(f"episode.json 里的{what} {miss} 在 series.json 里找不到")
    return [by[i] for i in ids]


def refs_for(series_dir, s, e, part_tag, multi, max_refs=None, label=""):
    """参考图顺序：出场角色 → 有设定图的群体角色 → 场景图 → 故事板（永远最后）。"""
    cast = pick(s.get("characters", []), e.get("cast", []), "角色")
    groups = pick(s.get("groups", []), e.get("groups", []), "群体角色")
    scenes = pick(s.get("scenes", []), [e["scene"]] if e.get("scene") else [], "场景")
    refs = [{"kind": "char", "name": c["name"], "file": c["ref"], "item": c} for c in cast]
    refs += [{"kind": "group", "name": g["name"], "file": g["ref"], "item": g} for g in groups if g.get("ref")]
    refs += [{"kind": "scene", "name": x["name"], "file": x["ref"], "item": x} for x in scenes if x.get("ref")]
    refs.append({"kind": "board", "name": "故事板", "file": f"故事板_{part_tag}.png" if multi else "故事板.png",
                 "item": None})
    if max_refs and len(refs) > max_refs:
        sys.exit(f"这集要传 {len(refs)} 张参考图，超过 {label} 的上限 {max_refs}。把配角设定图用 "
                 f"`python grid.py grid 配角合图.png 图1 图2 ...` 拼成一张，或者减少出场角色")
    for i, r in enumerate(refs, 1):
        r["n"] = i
        if r["kind"] != "board" and not os.path.exists(os.path.join(series_dir, r["file"])):
            warn(f"提醒：{r['file']} 还不存在，先出好设定图再生成视频")
    return refs, cast, groups, scenes


def who_is(refs):
    return "，".join(f"图 {r['n']} 是{r['name']}" for r in refs if r["kind"] in ("char", "group"))


def storyboard_prompt(s, e, part, refs, groups, scenes, out_name):
    shots = part["shots"]
    n = len(shots)
    rows, cols = grid_of(n)
    who = who_is(refs)
    lines = [f"画一张 {s.get('ratio', '16:9')} 的{grid_name(n)}分镜草图（{rows} 行 {cols} 列，共 {n} 格），"
             f"用黑白铅笔线稿，不上色，背景从简，格子之间留白分隔，每格左上角写镜头编号，除编号外不写任何字。"
             + (f"角色长相看参考图：{who}。" if who else "")]
    if scenes:
        lines.append(f"所有格子都发生在同一个{scenes[0]['name']}，时间都是{e.get('time', '白天')}。")
    extra = [f"{g['name']}：{g['look']}" for g in groups if not g.get("ref")]
    if extra:
        lines.append("；".join(extra) + "。")
    lines.append("")
    for i, sh in enumerate(shots, 1):
        lines.append(f"第 {i} 格：{sh.get('sketch') or sh['desc']}。")
    sel = "、".join(f"图{r['n']} {r['name']}设定图" for r in refs if r["kind"] != "board")
    head = image_head(s, f"参考图（按顺序）：{sel}｜比例 {s.get('ratio', '16:9')}｜"
                         f"一次出 4 张选格数和编号都对的 1 张｜保存为 {out_name}")
    return head + "\n" + CUT + "\n\n" + "\n".join(lines)


def video_prompt(s, e, shots, refs, groups, scenes, start, dur, seg_label, model, note=""):
    cfg = MODELS[model]
    tok = lambda n: cfg["tok"].format(n=n)
    board = next(r for r in refs if r["kind"] == "board")
    scene_ref = next((r for r in refs if r["kind"] == "scene"), None)
    has_lines = any(sh.get("line") for sh in shots)

    lines = [f"{tok(board['n'])} 是分镜故事板，只用来确定每个镜头的构图、景别、运镜和动作节奏；"
             f"成片是完整的动画画面，不要出现故事板本身、宫格边框或铅笔线条。{note}", "",
             "出场角色（长相以参考图为准，全片保持一致）："]
    for r in refs:
        if r["kind"] == "char":
            lines.append(f"- {tok(r['n'])} {r['name']}：{r['item']['look']}")
        elif r["kind"] == "group":
            lines.append(f"- {tok(r['n'])} {r['name']}：{r['item']['look']}")
    for g in groups:
        if not g.get("ref"):
            lines.append(f"- {g['name']}（没有参考图）：{g['look']}")
    lines.append("")
    lines.append("画面风格：" + s.get("style", ""))
    if has_lines:
        lines.append("声音：只说镜头里写明的台词，其余时间角色不说话，靠动作和表情。")
    elif not s.get("dialogue"):
        lines.append("声音：全片没有台词，只有音效和配乐。")
    if scenes:
        place = scenes[0]
        txt = f"地点：全片都在同一个{place['name']}，同一个{e.get('time', '白天')}：{place['look']}。"
        if scene_ref:
            txt += f"场景参考 {tok(scene_ref['n'])}。"
        lines.append(txt)
    if s.get("safety"):
        lines.append("内容要求：" + s["safety"])
    if e.get("continuity"):
        lines.append("连贯：" + "；".join(e["continuity"]) + "。")
    lines.append("")
    t = start
    for i, sh in enumerate(shots, 1):
        lines.append(f"镜头 {sh.get('_no', i)}（{fmt(t)}–{fmt(t + sh['dur'])} 秒）：{sh['desc']}。")
        sound = f"声音：{sh.get('sfx', '')}"
        if sh.get("line"):
            sound += f"；台词：{sh['line']}"
        lines.append(sound)
        lines.append("")
        t += sh["dur"]
    lines.append("全片不出现任何文字、字幕、水印和商标。")
    dur_txt = f"{round(dur)} 秒" if cfg["int_dur"] else f"{fmt(dur)} 秒"
    order = "、".join(f"{tok(r['n'])} {r['name']}" + ("" if r["kind"] == "board" else "设定图") for r in refs)
    head = (f"【{cfg['where']}｜{s.get('ratio', '16:9')}｜{dur_txt}｜{cfg['res']}｜{seg_label}】\n"
            f"【参考图：{cfg['attach']}：{order}】")
    return head + "\n" + CUT + "\n\n" + "\n".join(lines)


def episode(series_dir, s, ep, args, override):
    ep_dir = os.path.join(series_dir, ep)
    e = load(os.path.join(ep_dir, "episode.json"))
    wanted = models_for(s, override)
    models = check_parts(e, wanted)
    parts = e["parts"]
    multi = len(parts) > 1
    per = e["duration"] / len(parts)
    part_arg = (pop_opt(args, "--part") or "A").upper()
    if part_arg not in TAGS[:len(parts)]:
        sys.exit(f"这集只有 {len(parts)} 段（{'、'.join(TAGS[:len(parts)])}），没有第 {part_arg} 段")
    pi = TAGS.index(part_arg)
    nshots = len(parts[pi]["shots"])
    out = os.path.join(ep_dir, "prompts")
    ep_name = os.path.basename(os.path.normpath(ep_dir))

    def shot_no(text):
        try:
            k = int(text)
        except ValueError:
            sys.exit(f"镜头号要是数字：{text}")
        if not 1 <= k <= nshots:
            sys.exit(f"第 {part_arg} 段只有 {nshots} 个镜头，没有镜头 {k}")
        return k

    def model_refs(m, tag):
        return refs_for(series_dir, s, e, tag, multi, MODELS[m]["max_refs"], MODELS[m]["label"])

    if args and args[0] == "check":
        for m in models:
            for k in range(len(parts)):
                model_refs(m, TAGS[k])
        print(f"检查通过：{len(parts)} 段，每段 {fmt(per)} 秒，镜头数 {[len(p['shots']) for p in parts]}，"
              f"可用模型：{'、'.join(models)}")
        return

    if args and args[0] == "log":
        write_log(series_dir, ep, e)
        return

    if args and args[0] == "panel":
        if len(args) < 2:
            sys.exit("用法：make_prompts.py SERIES epNN panel 6")
        k = shot_no(args[1])
        refs, _, _, _ = refs_for(series_dir, s, e, part_arg, multi)
        sh = parts[pi]["shots"][k - 1]
        body = (f"画一格分镜草图，比例和{grid_name(nshots)}里的一格一样。黑白铅笔线稿，不上色，背景从简，"
                f"左上角写编号 {k}，除编号外不写字。角色长相看参考图：{who_is(refs)}。\n\n"
                f"第 {k} 格：{sh.get('sketch') or sh['desc']}。")
        head = image_head(s, "参考图：出场角色设定图｜出 4 张选 1 张｜用 grid.py grid 拼回宫格")
        write(os.path.join(out, f"故事板单格_{part_arg}{k}.txt"), head + "\n" + CUT + "\n\n" + body)
        return

    if args and args[0] == "patch":
        if len(args) < 2:
            sys.exit("用法：make_prompts.py SERIES epNN patch 5-6（只补一格写 5-5）")
        ab = args[1].split("-")
        a, b = shot_no(ab[0]), shot_no(ab[-1])
        if a > b:
            sys.exit(f"补拍区间要从小到大：{a}-{b} 应该写成 {b}-{a}")
        shots = parts[pi]["shots"]
        start = sum(x["dur"] for x in shots[:a - 1])
        sel = [dict(shots[i - 1], _no=i) for i in range(a, b + 1)]
        dur = sum(x["dur"] for x in sel)
        for m in models:
            cfg = MODELS[m]
            if dur < cfg["min_seg"]:
                warn(f"提醒：补拍只有 {fmt(dur)} 秒，{cfg['label']} 最短 {cfg['min_seg']} 秒，"
                     "可以多带一个相邻镜头，换的时候只用中间那段")
            refs, _, groups, scenes = model_refs(m, part_arg)
            note = f"这次只生成故事板第 {a}–{b} 格，前后都是硬切。"
            text = video_prompt(s, e, sel, refs, groups, scenes, 0, dur,
                                f"补拍第 {part_arg} 段镜头 {a}–{b}", m, note)
            write(os.path.join(out, f"补拍_{m}_{part_arg}{a}-{b}.txt"), text)
        print(f"要换掉的时间段：第 {part_arg} 段里的 {fmt(start)}–{fmt(start + dur)} 秒。"
              f"python compile.py replace 第{part_arg}段.mp4 {fmt(start)} {fmt(start + dur)} 补拍.mp4 新.mp4")
        if multi:
            off = per * pi
            print(f"如果已经拼成整集，换的是整集里的 {fmt(off + start)}–{fmt(off + start + dur)} 秒")
        return

    for m in set(wanted) - set(models):
        for f in sorted(os.listdir(out)) if os.path.isdir(out) else []:
            if f.startswith(f"2_视频_{m}"):
                os.remove(os.path.join(out, f))
                print(f"删掉了过期的 {f}（这集放不进 {MODELS[m]['label']}）")
    for k, p in enumerate(parts):
        tag = TAGS[k]
        suffix = f"_{tag}" if multi else ""
        label = f"第 {tag} 段（共 {len(parts)} 段）" if multi else "整集"
        refs, _, groups, scenes = refs_for(series_dir, s, e, tag, multi)
        write(os.path.join(out, f"1_故事板{suffix}.txt"),
              storyboard_prompt(s, e, p, refs, groups, scenes, f"{ep_name}/故事板{suffix}.png"))
        for m in models:
            refs, _, groups, scenes = model_refs(m, tag)
            write(os.path.join(out, f"2_视频_{m}{suffix}.txt"),
                  video_prompt(s, e, p["shots"], refs, groups, scenes, 0, per, label, m))
        print(f"{label}：{len(p['shots'])} 格（{'×'.join(map(str, grid_of(len(p['shots']))))}），"
              f"参考图 {len(refs)} 张，模型：{'、'.join(models)}")


# ---------- 已拍记录 ----------

LOG_HEAD = "| 集 | 名字 | 地点 | 目标 | 用到的招牌能力 | 结尾笑点 |"


def write_log(series_dir, ep, e):
    lg = e.get("log") or {}
    if not lg.get("goal") or not lg.get("ending"):
        sys.exit("episode.json 的 log 里至少写 goal 和 ending，再记录")
    s = load(os.path.join(series_dir, "series.json"))
    place = next((x["name"] for x in s.get("scenes", []) if x.get("id") == e.get("scene")), e.get("scene", ""))
    cell = lambda x: str(x).replace("|", "／").replace("\n", " ").strip()
    row = "| " + " | ".join(cell(x) for x in (
        ep, e.get("title", ""), place, lg["goal"], "、".join(lg.get("abilities", [])), lg["ending"])) + " |"
    path = os.path.join(series_dir, "log.md")
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = f.read().rstrip("\n").split("\n")
    if not any(l.startswith("| 集 |") for l in lines):
        lines = ["# 已拍记录", "", LOG_HEAD, "| --- | --- | --- | --- | --- | --- |"]
    hit = [i for i, l in enumerate(lines) if l.startswith(f"| {ep} |")]
    if hit:
        lines[hit[0]] = row
        what = "更新了"
    else:
        lines.append(row)
        what = "记上了"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{what} {path}：{row}")


def main():
    args = sys.argv[1:]
    override = pop_opt(args, "--model")
    if len(args) < 2:
        sys.exit(__doc__)
    series_dir, what, rest = args[0], args[1], args[2:]
    s = load(os.path.join(series_dir, "series.json"))
    validate_series(s)
    if what == "sheets":
        sheets(series_dir, s)
    else:
        episode(series_dir, s, what, rest, override)


if __name__ == "__main__":
    main()

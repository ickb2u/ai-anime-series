# -*- coding: utf-8 -*-
"""拼接：1 分钟的上下两段、合集；换掉成片里的一段。只用 ffmpeg。

用法：
  python compile.py concat 输出.mp4 A.mp4 B.mp4 ...            按顺序拼成一条（上下两段、几集拼合集都用它）
  python compile.py concat 输出.mp4 ep01.mp4 ep02.mp4 --titles "Episode 1" "Episode 2"
                                                                合集每集前加 1.5 秒黑底白字小标题
  python compile.py replace 成片.mp4 开始秒 结束秒 补拍.mp4 输出.mp4
                                                                把成片里 [开始, 结束) 这段换成补拍（补拍长了裁掉，短了定格补齐，总时长不变）
  python compile.py loudnorm 输入.mp4 输出.mp4                   响度标准化到 YouTube 的 -14 LUFS（视频不重编码）
  python compile.py vertical 输入.mp4 输出.mp4 [--mode blur|crop]
                                                                横屏转 9:16 竖屏（1080×1920），发 Shorts 用；
                                                                blur（默认）：画面完整，上下是模糊背景；crop：裁中间，画面满屏

concat / replace 加 --loudnorm：拼完顺手做响度标准化。
所有片段先统一成第一条的分辨率、30 帧、立体声再拼，避免花屏和音画不同步。
"""
import json
import os
import subprocess
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8")

FONTS = ["C:/Windows/Fonts/msyhbd.ttc", "/System/Library/Fonts/PingFang.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit("ffmpeg 出错：\n" + r.stderr[-1500:])
    return r


def size(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
             "-of", "json", path])
    s = json.loads(r.stdout)["streams"][0]
    return s["width"], s["height"]


def duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(r.stdout.strip() or 0)


def need(path):
    if not os.path.exists(path):
        sys.exit(f"找不到文件：{path}")


def flag(args, name):
    if name in args:
        args.remove(name)
        return True
    return False


def has_audio(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path])
    return bool(r.stdout.strip())


def normalize(src, dst, w, h, start=None, dur=None):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", src]
    if not has_audio(src):
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest"]
    vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps=30,setsar=1,format=yuv420p"
    af = "aresample=44100"
    if dur is not None:
        # 素材比要的短时：最后一帧定格、音频补静音，再统一裁到 dur，保证总时长不变
        vf += f",tpad=stop_mode=clone:stop_duration={dur}"
        af += ",apad"
        cmd += ["-t", str(dur)]
    cmd += ["-vf", vf, "-af", af,
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-c:a", "aac", "-ar", "44100", "-ac", "2", dst]
    run(cmd)


def title_card(text, dst, w, h):
    from PIL import Image, ImageDraw, ImageFont
    font = next((ImageFont.truetype(p, h // 12) for p in FONTS if os.path.exists(p)), ImageFont.load_default())
    im = Image.new("RGB", (w, h), "black")
    d = ImageDraw.Draw(im)
    tw = d.textlength(text, font=font)
    d.text(((w - tw) / 2, h / 2 - h // 20), text, fill="white", font=font)
    png = dst + ".png"
    im.save(png)
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", "1.5", "-i", png, "-f", "lavfi", "-t", "1.5",
         "-i", "anullsrc=r=44100:cl=stereo", "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-c:a", "aac",
         "-ar", "44100", "-ac", "2", dst])
    os.remove(png)


def concat_files(parts, out):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        for p in parts:
            f.write("file '%s'\n" % os.path.abspath(p).replace("\\", "/").replace("'", r"'\''"))
        lst = f.name
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    os.remove(lst)


def loudnorm(src, dst):
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", dst])


def finish(tmp_out, out, norm):
    if norm:
        loudnorm(tmp_out, out)
        os.remove(tmp_out)
    else:
        os.replace(tmp_out, out)


def cmd_concat(args):
    norm = flag(args, "--loudnorm")
    titles = []
    if "--titles" in args:
        i = args.index("--titles")
        titles = args[i + 1:]
        args = args[:i]
    if len(args) < 2:
        sys.exit("至少给一条视频：python compile.py concat 输出.mp4 A.mp4 B.mp4 ...")
    out, files = args[0], args[1:]
    for f in files:
        need(f)
    if len(titles) > len(files):
        print(f"提醒：给了 {len(titles)} 个标题、{len(files)} 条视频，多出来的标题不用")
    w, h = size(files[0])
    tmp = tempfile.mkdtemp()
    parts = []
    for k, f in enumerate(files):
        if k < len(titles):
            t = os.path.join(tmp, f"t{k}.mp4")
            title_card(titles[k], t, w, h)
            parts.append(t)
        n = os.path.join(tmp, f"{k}.mp4")
        normalize(f, n, w, h)
        parts.append(n)
    joined = os.path.join(tmp, "joined.mp4")
    concat_files(parts, joined)
    finish(joined, out, norm)
    print(f"拼好了：{out}（{len(files)} 条，{w}×{h}，{duration(out):.1f} 秒{'，已响度标准化' if norm else ''}）")


def cmd_replace(args):
    norm = flag(args, "--loudnorm")
    if len(args) != 5:
        sys.exit("用法：python compile.py replace 成片.mp4 开始秒 结束秒 补拍.mp4 输出.mp4")
    base, a, b, patch, out = args[0], float(args[1]), float(args[2]), args[3], args[4]
    need(base)
    need(patch)
    total = duration(base)
    if not 0 <= a < b:
        sys.exit(f"时间段不对：开始 {a:g} 要小于结束 {b:g}，且不能是负数")
    if a >= total:
        sys.exit(f"开始 {a:g} 秒超出成片长度 {total:.1f} 秒")
    b = min(b, total)
    pd = duration(patch)
    if pd + 0.05 < b - a:
        print(f"提醒：补拍只有 {pd:.1f} 秒，要换的是 {b - a:g} 秒，最后一帧会定格补齐 {b - a - pd:.1f} 秒")
    w, h = size(base)
    tmp = tempfile.mkdtemp()
    parts = []
    if a > 0.01:
        parts.append(os.path.join(tmp, "0.mp4"))
        normalize(base, parts[-1], w, h, 0, a)
    parts.append(os.path.join(tmp, "1.mp4"))
    normalize(patch, parts[-1], w, h, 0, b - a)
    if total - b > 0.05:
        parts.append(os.path.join(tmp, "2.mp4"))
        normalize(base, parts[-1], w, h, b, None)
    joined = os.path.join(tmp, "joined.mp4")
    concat_files(parts, joined)
    finish(joined, out, norm)
    print(f"换好了：{out}（{a:g}–{b:g} 秒换成补拍，总长 {duration(out):.1f} 秒）")


def cmd_loudnorm(args):
    if len(args) != 2:
        sys.exit("用法：python compile.py loudnorm 输入.mp4 输出.mp4")
    need(args[0])
    loudnorm(args[0], args[1])
    print(f"响度标准化好了：{args[1]}（-14 LUFS，YouTube 推荐）")


def cmd_vertical(args):
    mode = "blur"
    if "--mode" in args:
        i = args.index("--mode")
        mode = args[i + 1]
        del args[i:i + 2]
    if len(args) != 2 or mode not in ("blur", "crop"):
        sys.exit("用法：python compile.py vertical 输入.mp4 输出.mp4 [--mode blur|crop]")
    src, out = args
    need(src)
    if mode == "crop":
        vf = "scale=-2:1920,crop=1080:1920,setsar=1,format=yuv420p"
    else:
        # 背景在 1/4 尺寸上模糊再放大，省时间
        vf = ("split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=8,"
              "scale=1080:1920[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex" if mode == "blur" else "-vf", vf,
           "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-r", "30"]
    cmd += ["-c:a", "aac", "-ar", "44100", "-ac", "2"] if has_audio(src) else ["-an"]
    run(cmd + [out])
    d = duration(out)
    print(f"竖屏好了：{out}（1080×1920，{d:.1f} 秒，{mode}）")
    if d > 180:
        print("提醒：Shorts 最长 3 分钟")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    {"concat": cmd_concat, "replace": cmd_replace, "loudnorm": cmd_loudnorm,
     "vertical": cmd_vertical}.get(cmd, lambda a: sys.exit(__doc__))(args)


if __name__ == "__main__":
    main()

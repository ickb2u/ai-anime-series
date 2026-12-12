# -*- coding: utf-8 -*-
"""脚本回归测试：python -m pytest tests -q（需要 ffmpeg 和 Pillow）。"""
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "scripts")
EXAMPLE = os.path.join(ROOT, "examples", "bean-biscuit")
HAS_FFMPEG = shutil.which("ffmpeg") is not None


def run(script, *args, ok=True):
    r = subprocess.run([sys.executable, os.path.join(S, script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8")
    out = r.stdout + r.stderr
    if ok:
        assert r.returncode == 0, out
    else:
        assert r.returncode != 0, out
    return out


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def make_clip(path, secs, audio=True, size="320x180"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s={size}:d={secs}:r=24"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=d={secs}", "-shortest"]
    subprocess.run(cmd + [path], check=True)
    return path


@pytest.fixture
def series(tmp_path):
    d = tmp_path / "bb"
    shutil.copytree(EXAMPLE, d)
    shutil.rmtree(d / "ep01" / "prompts")
    return d


def set_episode(series, **kw):
    p = series / "ep01" / "episode.json"
    e = json.loads(p.read_text(encoding="utf-8"))
    e.update(kw)
    p.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
    return e


# ---------- make_prompts ----------

def test_prompts_match_committed_example(series):
    run("make_prompts.py", series, "ep01")
    for name in ("1_故事板.txt", "2_视频_seedance.txt", "2_视频_happywan.txt"):
        got = (series / "ep01" / "prompts" / name).read_text(encoding="utf-8")
        want = open(os.path.join(EXAMPLE, "ep01", "prompts", name), encoding="utf-8").read()
        assert got == want, name


def test_sheets(series):
    run("make_prompts.py", series, "sheets")
    assert (series / "prompts" / "设定_豆豆.txt").exists()
    assert (series / "prompts" / "场景_小农场.txt").exists()


@pytest.mark.parametrize("args, msg", [
    (["panel", "12"], "没有镜头 12"),
    (["panel", "x"], "要是数字"),
    (["patch", "6-5"], "从小到大"),
    (["patch", "5-6", "--part", "B"], "没有第 B 段"),
])
def test_bad_args_give_clear_errors(series, args, msg):
    out = run("make_prompts.py", series, "ep01", *args, ok=False)
    assert msg in out and "Traceback" not in out


def test_duration_mismatch(series):
    e = set_episode(series)
    e["parts"][0]["shots"][0]["dur"] = 4
    set_episode(series, parts=e["parts"])
    assert "差 -1 秒" in run("make_prompts.py", series, "ep01", ok=False)


def test_segment_too_long_reported_first(series):
    set_episode(series, duration=60)
    assert "要拆成 2 段" in run("make_prompts.py", series, "ep01", ok=False)


def test_bad_json(series):
    (series / "ep01" / "episode.json").write_text('{"a": 1,}', encoding="utf-8")
    assert "不是合法的 JSON" in run("make_prompts.py", series, "ep01", ok=False)


def test_one_minute_two_parts(series):
    e = set_episode(series)
    set_episode(series, duration=60, parts=[e["parts"][0], e["parts"][0]])
    out = run("make_prompts.py", series, "ep01", "patch", "5-6", "--part", "B")
    assert "整集里的 42–49 秒" in out
    run("make_prompts.py", series, "ep01")
    assert (series / "ep01" / "prompts" / "2_视频_happywan_B.txt").exists()


def test_log_is_idempotent(series):
    run("make_prompts.py", series, "ep01", "log")
    run("make_prompts.py", series, "ep01", "log")
    text = (series / "log.md").read_text(encoding="utf-8")
    assert text.count("| ep01 |") == 1


def test_45s_only_happywan(series):
    run("make_prompts.py", series, "ep01")          # 先按 30 秒出一次，留下 seedance 文件
    e = set_episode(series)
    e["parts"][0]["shots"][-1]["dur"] += 15
    set_episode(series, duration=45, parts=e["parts"])
    out = run("make_prompts.py", series, "ep01")
    assert "这集不出 seedance" in out and "删掉了过期的" in out
    prompts = series / "ep01" / "prompts"
    assert not (prompts / "2_视频_seedance.txt").exists()
    text = (prompts / "2_视频_happywan.txt").read_text(encoding="utf-8")
    assert "45 秒" in text and "@图" not in text and "图4 是分镜故事板" in text


def test_model_override_and_unknown(series):
    run("make_prompts.py", series, "ep01", "--model", "happywan")
    prompts = series / "ep01" / "prompts"
    assert (prompts / "2_视频_happywan.txt").exists() and not (prompts / "2_视频_seedance.txt").exists()
    assert "不认识的视频模型" in run("make_prompts.py", series, "ep01", "--model", "sora", ok=False)


def test_ref_limit_per_model(series, monkeypatch):
    monkeypatch.setenv("SEEDANCE_MAX_REFS", "3")
    out = run("make_prompts.py", series, "ep01", "--model", "seedance", ok=False)
    assert "Seedance 2.5 的上限 3" in out
    run("make_prompts.py", series, "ep01", "--model", "happywan")


def test_lines_and_safety_in_prompt(series):
    run("make_prompts.py", series, "ep01")
    text = (series / "ep01" / "prompts" / "2_视频_seedance.txt").read_text(encoding="utf-8")
    assert "台词：豆豆（童声，兴奋）：“One!”" in text
    assert "内容要求：面向 3–6 岁儿童" in text
    assert "@图4 是分镜故事板" in text


def test_patch_writes_one_file_per_model(series):
    run("make_prompts.py", series, "ep01", "patch", "5-6")
    prompts = series / "ep01" / "prompts"
    assert (prompts / "补拍_seedance_A5-6.txt").exists() and (prompts / "补拍_happywan_A5-6.txt").exists()


def test_check(series):
    assert "检查通过" in run("make_prompts.py", series, "ep01", "check")


# ---------- compile ----------

needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="需要 ffmpeg")


@needs_ffmpeg
def test_replace_keeps_total_length(tmp_path):
    base = make_clip(str(tmp_path / "a.mp4"), 10)
    patch = make_clip(str(tmp_path / "b.mp4"), 2, audio=False)
    for a, b in [(0, 3), (4, 7), (8, 12)]:
        out = str(tmp_path / f"o{a}.mp4")
        run("compile.py", "replace", base, a, b, patch, out)
        assert abs(duration(out) - 10) < 0.2


@needs_ffmpeg
def test_replace_rejects_bad_range(tmp_path):
    base = make_clip(str(tmp_path / "a.mp4"), 4)
    run("compile.py", "replace", base, 3, 1, base, str(tmp_path / "o.mp4"), ok=False)


@needs_ffmpeg
def test_concat_titles_and_loudnorm(tmp_path):
    a = make_clip(str(tmp_path / "a.mp4"), 2)
    b = make_clip(str(tmp_path / "b.mp4"), 2, audio=False, size="640x360")
    out = str(tmp_path / "c.mp4")
    run("compile.py", "concat", out, a, b, "--titles", "第1集", "第2集", "--loudnorm")
    assert abs(duration(out) - 7) < 0.3


@needs_ffmpeg
def test_vertical(tmp_path):
    a = make_clip(str(tmp_path / "a.mp4"), 2)
    for mode in ("blur", "crop"):
        out = str(tmp_path / f"v_{mode}.mp4")
        run("compile.py", "vertical", a, out, "--mode", mode)
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", out], capture_output=True, text=True)
        assert r.stdout.strip() == "1080,1920"


# ---------- grid / review ----------

def test_grid_split_roundtrip(tmp_path):
    from PIL import Image
    files = []
    for i in range(6):
        p = str(tmp_path / f"{i}.png")
        Image.new("RGB", (160, 90), (i * 40, 100, 200)).save(p)
        files.append(p)
    out = str(tmp_path / "g.png")
    assert "2×3" in run("grid.py", "grid", out, *files)
    run("grid.py", "split", out, str(tmp_path / "cut"), "--rows", "2", "--cols", "3")
    assert len(os.listdir(tmp_path / "cut")) == 6


@needs_ffmpeg
def test_review_reports_expected_cuts(series):
    clips = series / "ep01" / "clips"
    clips.mkdir(exist_ok=True)
    make_clip(str(clips / "x.mp4"), 30)
    out = run("review_clip.py", series, "ep01")
    assert "镜头表预期切换" in out
    assert (series / "ep01" / "review" / "x_帧.jpg").exists()

#!/usr/bin/env python3
"""Windows 演绎合成器：把真实 Blender 捕获序列合成为瑞士网格版式的多光标动画。

替代原 macOS 版的 film.swift + swiftc。仅依赖 Python 3 + Pillow + FFmpeg，
不联网、不上传、不生成音乐。数据契约与 assets/story.json 一致。
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import struct
import subprocess as sp
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent.parent / "assets" / "mg"
BG = (11, 12, 14)
GRID = (30, 32, 36)
WHITE = (242, 243, 245)
MUTED = (150, 154, 162)
ACCENT = (255, 90, 54)
CURSOR_COLORS = [(255, 90, 54), (86, 196, 232), (246, 196, 72),
                 (120, 214, 148), (186, 148, 255), (240, 240, 240)]

FONT_CANDIDATES = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
                   r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
CALLIGRAPHY_FONT = r"C:\Windows\Fonts\simkai.ttf"
SEAL_FONT = r"C:\Windows\Fonts\simkai.ttf"
_SLOGAN_CACHE = {}


def need(test, msg):
    if not test:
        raise ValueError(msg)


def dims(p):
    with p.open("rb") as f:
        h = f.read(24)
    need(h[:8] == b"\x89PNG\r\n\x1a\n", str(p) + " 请提供 PNG 原图或帧序列")
    w, h = struct.unpack(">II", h[16:24])
    need(w and h, "图片尺寸无效")
    return w, h


def font(size, bold=False):
    for cand in FONT_CANDIDATES:
        if Path(cand).is_file():
            try:
                return ImageFont.truetype(cand, size)
            except OSError:
                continue
    return ImageFont.load_default()


def text(draw, xy, s, size, color=WHITE, bold=False, anchor=None):
    draw.text(xy, s, font=font(size, bold), fill=color, anchor=anchor)


def fit(img, box):
    """按比例缩放居中到 box=(x,y,w,h)，返回 (缩放图, 实际位置)。"""
    x, y, bw, bh = box
    mul = min(bw / img.width, bh / img.height)
    nw, nh = max(1, round(img.width * mul)), max(1, round(img.height * mul))
    r = img.resize((nw, nh), Image.Resampling.LANCZOS).convert("RGBA")
    return r, (round(x + (bw - nw) / 2), round(y + (bh - nh) / 2))


def paste(canvas, img, box):
    r, pos = fit(img, box)
    canvas.alpha_composite(r, pos)
    return pos, r.size


def wipe(canvas, old, new, box, progress):
    """同机位左右擦除对比：左侧旧图，右侧新图。"""
    x, y, bw, bh = box
    ro, po = fit(old, box)
    rn, pn = fit(new, box)
    cut = round(po[0] + ro.width * max(0.0, min(1.0, progress)))
    # 旧图完整打底
    canvas.alpha_composite(ro, po)
    # 新图只保留擦除线右侧
    if cut < pn[0] + rn.width:
        sx = max(0, cut - pn[0])
        crop = rn.crop((sx, 0, rn.width, rn.height))
        canvas.alpha_composite(crop, (pn[0] + sx, pn[1]))
    d = ImageDraw.Draw(canvas)
    d.line([(cut, po[1]), (cut, po[1] + ro.height)], fill=ACCENT, width=3)
    text(d, (po[0] + 14, po[1] + ro.height - 38), "BEFORE", 20, MUTED, True)
    text(d, (po[0] + ro.width - 14, po[1] + ro.height - 38), "AFTER", 20, ACCENT, True, "ra")


def smooth(a):
    v = max(0.0, min(1.0, a))
    return v * v * (3 - 2 * v)


def lerp_path(points, t):
    """points: [[abs_t, x, y, event?], ...]，返回 (x, y, event|None)。"""
    if not points:
        return None
    if t <= points[0][0]:
        return points[0][1], points[0][2], None
    for a, b in zip(points, points[1:]):
        if a[0] <= t <= b[0]:
            span = max(1e-6, b[0] - a[0])
            u = smooth((t - a[0]) / span)
            return a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u, b[3] if len(b) > 3 else None
    return points[-1][1], points[-1][2], None


def draw_cursor(d, x, y, color, label="", event=None, W=1920, H=1080):
    x, y = int(x), int(y)
    # 箭头指针
    poly = [(x, y), (x, y + 26), (x + 7, y + 20), (x + 13, y + 31),
            (x + 18, y + 28), (x + 12, y + 17), (x + 21, y + 16)]
    d.polygon(poly, fill=color, outline=(10, 10, 12))
    if event == "tap":
        d.ellipse([x - 14, y - 14, x + 14, y + 14], outline=color, width=3)
    elif event in ("pull", "snap"):
        d.line([(x - 8, y - 8), (x + 8, y + 8)], fill=color, width=2)
    if label:
        f = font(18, True)
        tw = d.textbbox((0, 0), label, font=f)[2]
        bx = min(W - tw - 24, x + 22)
        by = max(8, y - 30)
        d.rounded_rectangle([bx - 8, by - 4, bx + tw + 8, by + 26], radius=4, fill=(18, 19, 22))
        d.text((bx, by), label, font=f, fill=color)


def make_background(W, H):
    bg = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(bg)
    step = max(40, round(W / 24))
    for x in range(0, W, step):
        d.line([(x, 0), (x, H)], fill=GRID, width=1)
    for y in range(0, H, step):
        d.line([(0, y), (W, y)], fill=GRID, width=1)
    d.line([(0, 0), (W, 0)], fill=ACCENT, width=3)
    return bg


def build_timeline(cfg):
    """展开 shot 与光标路径，统一使用 1920x1080 版式坐标系。"""
    W, H = 1920, 1080
    intro = float(cfg.get("introSeconds", 2.4))
    cfg["_intro"] = intro
    sec = intro
    segments = []
    all_paths = []
    pen = 0

    def register(tag, points, sampled=False):
        nonlocal pen
        all_paths.append(dict(role=tag, pen=pen % 8, sampled=sampled, points=points))
        pen += 1

    def shot_box(product):
        # 沿用原 film.py 的归一化映射，保证 story.json 的光标点可直接复用
        if product:
            return (786, 217, 1054, 726)
        return (80, 100, 1760, round(1760 * 1340 / 2740))

    def to_canvas(pts, w, h, box):
        x, y, bw, bh = box
        mul = min(bw / w, bh / h)
        ox = x + (bw - w * mul) / 2
        oy = y + (bh - h * mul) / 2
        out = []
        for row in pts:
            t, u, v = row[0], row[1], row[2]
            out.append([t, (ox + u * w * mul) / W, (oy + v * h * mul) / H] + list(row[3:]))
        return out

    for i, shot in enumerate(cfg["shots"]):
        s = float(shot["seconds"])
        need(s >= 0.5, "镜头时长至少半秒")
        files = [Path(f) for f in sorted(glob.glob(str(Path(cfg["_root"]) / shot["frames"])))]
        need(files, "没有可用帧 " + shot["frames"])
        w, h = dims(files[0])
        need(all(dims(p) == (w, h) for p in files), "同一镜头帧尺寸不一致: " + shot["frames"])
        box = shot_box(bool(shot.get("product")))
        for tr in shot.get("tracks", []):
            if "object" in tr:
                marker = Path(cfg["_root"]) / shot["markers"] if "markers" in shot else files[0].parent / "markers.json"
                rows = json.loads(marker.read_text(encoding="utf-8"))
                index = {row["file"]: row["points"] for row in rows}
                pts = []
                for frame, f in enumerate(files):
                    pt = index.get(f.name, {}).get(tr["object"])
                    t = frame * s / len(files)
                    if pt and tr.get("start", 0) <= t <= tr.get("end", s):
                        pts.append([sec + t, pt[0], pt[1]])
                need(len(pts) >= 2, "没有连续可见的对象投影 " + tr["object"])
                register(tr.get("tag", ""), to_canvas(pts, w, h, box), True)
            else:
                pts = []
                last = -1
                for t, u, v, *event in tr["points"]:
                    need(last < t <= s and t >= 0 and 0 <= u <= 1 and 0 <= v <= 1,
                         "光标点的时码或位置越界 " + shot["name"])
                    pts.append([sec + t, u, v] + event)
                    last = t
                need(len(pts) >= 2, "每条路径至少有两个点")
                register(tr.get("tag", ""), to_canvas(pts, w, h, box), bool(tr.get("sampled")))
        from_img = None
        if "from" in shot:
            from_img = (Path(cfg["_root"]) / shot["from"]).resolve()
            need(from_img.is_file(), "擦除对照图不存在: " + str(from_img))
        segments.append(dict(kind="shot", index=i + 1, at=sec, end=sec + s,
                             name=shot["name"], note=shot["note"], files=files,
                             from_img=from_img, product=bool(shot.get("product")), box=box))
        sec += s

    # 片尾：成图与初稿来回擦除 + 落版（支持按音乐卡点配置 tailSeconds）
    tail = float(cfg.get("tailSeconds", 8.0))
    segments.append(dict(kind="tail", at=sec, end=sec + tail))
    total = sec + tail
    r = min(1760 / dims(Path(cfg["_root"]) / cfg["hero"])[0],
            823 / dims(Path(cfg["_root"]) / cfg["hero"])[1]) * dims(Path(cfg["_root"]) / cfg["hero"])[0]
    pts = []
    tk = tail / 8.0
    for j in range(12, 135):
        u = j / 30
        if u * tk > tail:
            break
        v = 1 - smooth((u - .41) / 1.08) + smooth((u - 2.14) / 2.14)
        pts.append([sec + u * tk, (960 - r / 2 + r * v) / W, 560 / H,
                    "pull" if j in [14, 42, 68, 125] else None])
    register("", pts, True)
    return segments, all_paths, total


def slogan_layer(cfg, root):
    """艺术书法标语层：毛笔行书 + 朱砂印章 + 飞白笔触，缓存复用。"""
    s = cfg.get("slogan", "")
    if not s:
        return None
    key = (s, cfg.get("sloganFont", ""))
    if key in _SLOGAN_CACHE:
        return _SLOGAN_CACHE[key]
    fp = (root / cfg["sloganFont"]).resolve() if cfg.get("sloganFont") else None
    if not fp or not fp.is_file():
        fp = Path(CALLIGRAPHY_FONT)
    lw, lh = 900, 150
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = ImageFont.truetype(str(fp), 54)
    bb = d.textbbox((0, 0), s, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = 8, 8
    # 朱砂错版 + 浓墨主体（左上角浅色雾底上清晰有笔力）
    d.text((tx - 2, ty + 2), s, font=f, fill=(214, 68, 40, 130))
    d.text((tx, ty), s, font=f, fill=(24, 24, 26, 250))
    # 朱砂细笔收锋
    y_stroke = ty + th + 7
    d.line([(tx, y_stroke), (tx + tw, y_stroke - 2)], fill=ACCENT, width=3)
    # 朱砂小印
    sx, sy, ss = tx + tw + 14, ty + 10, 34
    d.rounded_rectangle([sx, sy, sx + ss, sy + ss], radius=4, fill=(196, 48, 34, 235))
    sf = ImageFont.truetype(SEAL_FONT, 13)
    d.text((sx + ss / 2, sy + 4), "造", font=sf, fill=(252, 246, 238, 255), anchor="ma")
    d.text((sx + ss / 2, sy + 18), "境", font=sf, fill=(252, 246, 238, 255), anchor="ma")
    _SLOGAN_CACHE[key] = (layer, tx, ty, tw, th)
    return _SLOGAN_CACHE[key]


def draw_slogan(canvas, cfg, root, t):
    """片头卡点书法标语：0.0 砸入并运笔展开，2.05 后淡出。"""
    item = slogan_layer(cfg, root)
    intro = cfg.get("_intro", 2.4)
    if item is None or t >= intro:
        return
    layer, tx, ty, tw, th = item
    reveal = smooth(t / 0.46)
    fade_in = smooth(t / 0.14)
    fade_out = 1.0 - smooth((t - (intro - 0.38)) / 0.38)
    alpha = fade_in * fade_out
    if alpha <= 0.001 or reveal <= 0.001:
        return
    scale = 1.15 - 0.15 * smooth(t / 0.38)
    cut = max(1, round(layer.width * reveal))
    crop = layer.crop((0, 0, cut, layer.height))
    cw, ch = max(1, round(crop.width * scale)), max(1, round(crop.height * scale))
    crop = crop.resize((cw, ch), Image.Resampling.LANCZOS)
    a = crop.getchannel("A").point(lambda v: round(v * alpha))
    crop.putalpha(a)
    # 擦除画面左上角内侧，仅片头 2.4 秒显示（对应红框位置）
    px = round(120 - (scale - 1.0) * 30)
    py = round(196 - (scale - 1.0) * 20)
    canvas.alpha_composite(crop, (px, py))


def render_frame(cfg, bg, images, segments, paths, t, W, H, brands):
    canvas = bg.copy()
    d = ImageDraw.Draw(canvas)
    seg = next((s for s in segments if s["at"] <= t < s["end"]), segments[-1])

    if seg["kind"] == "intro":
        u = smooth(t / cfg.get("_intro", 2.4))
        wipe(canvas, images[cfg["early"]], images[cfg["hero"]], (80, 100, 1760, 900), 0.15 + 0.7 * u)
        d = ImageDraw.Draw(canvas)
        d.rectangle([80, 40, 1840, 46], fill=ACCENT)
        if cfg.get("title"):
            x0, y0, x1, y1 = 60, 52, 980, 300
            sh = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
            sh[:, :, 0:3] = (11, 12, 14)
            yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
            fx = np.clip((x1 - (x0 + xx)) / 280.0, 0.0, 1.0)
            fy = np.clip((y1 - (y0 + yy)) / 55.0, 0.0, 1.0)
            sh[:, :, 3] = (175.0 * fx * fy).astype(np.uint8)
            canvas.alpha_composite(Image.fromarray(sh, "RGBA"), (x0, y0))
            d = ImageDraw.Draw(canvas)
            for k, line in enumerate(cfg["title"]):
                text(d, (80, 62 + k * 66), line, 58, WHITE, True)
        draw_slogan(canvas, cfg, Path(cfg["_root"]), t)
        text(d, (1840, 96), cfg["subtitle"], 22, MUTED, False, "ra")
        text(d, (80, 1000), "01 / INTRO", 20, ACCENT, True)
    elif seg["kind"] == "shot":
        box = seg["box"]
        idx = min(len(seg["files"]) - 1, int((t - seg["at"]) / (seg["end"] - seg["at"]) * len(seg["files"])))
        key = str(seg["files"][idx])
        if key not in images:
            images[key] = Image.open(seg["files"][idx])
        cur = images[key]
        if seg["product"]:
            paste(canvas, images[cfg["product"]], (80, 190, 670, 750))
            d = ImageDraw.Draw(canvas)
            text(d, (80, 158), cfg.get("productName", "产品原图"), 22, ACCENT, True)
            text(d, (80, 960), cfg.get("productLabel", "独立产品图"), 18, MUTED)
            paste(canvas, cur, box)
        elif seg["from_img"]:
            bkey = str(seg["from_img"])
            if bkey not in images:
                images[bkey] = Image.open(seg["from_img"])
            before = images[bkey]
            u = smooth((t - seg["at"]) / (seg["end"] - seg["at"]))
            wipe(canvas, before, cur, box, u)
        else:
            paste(canvas, cur, box)
        d = ImageDraw.Draw(canvas)
        d.line([(80, 990), (1840, 990)], fill=GRID, width=2)
        text(d, (80, 1006), "%02d  %s" % (seg["index"], seg["name"]), 30, WHITE, True)
        text(d, (80, 1046), seg["note"], 20, MUTED)
    else:
        u = (t - seg["at"]) * (8.0 / max(0.5, float(cfg.get("tailSeconds", 8.0))))
        if u < 4:
            wipe(canvas, images[cfg["early"]], images[cfg["hero"]], (80, 100, 1760, 900), 1 - smooth(u / 4))
        else:
            paste(canvas, images[cfg["hero"]], (80, 100, 1760, 900))
        d = ImageDraw.Draw(canvas)
        if cfg.get("title"):
            text(d, (80, 1010), " · ".join(cfg["title"]), 34, WHITE, True)
        text(d, (1840, 1018), cfg["subtitle"], 20, ACCENT, False, "ra")

    # 右上角品牌标志（两枚透明 PNG，各约占画宽 5%）
    if cfg.get("brand") and brands:
        bw = round(W * 0.05)
        for k, b in enumerate(brands[:2]):
            r = b.resize((bw, bw), Image.Resampling.LANCZOS)
            canvas.alpha_composite(r, (W - (k + 2) * bw - 24 - k * 12, 28))

    # 多光标轨迹
    d = ImageDraw.Draw(canvas)
    for p in paths:
        hit = lerp_path(p["points"], t)
        if hit is None:
            continue
        x, y, event = hit
        # 只在光标所属段附近显示，避免片头/片尾残留
        if not (p["points"][0][0] - 0.6 <= t <= p["points"][-1][0] + 0.6):
            continue
        color = CURSOR_COLORS[p["pen"] % len(CURSOR_COLORS)]
        draw_cursor(d, x * W, y * H, color, p["role"] if p["role"] and p["pen"] < 12 else "", event, W, H)
    return canvas.convert("RGB")


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("story", type=Path)
    a.add_argument("output", type=Path)
    a.add_argument("--width", type=int, default=1920)
    a.add_argument("--fps", type=int, choices=[24, 25, 30, 60], default=30)
    a.add_argument("--stills", action="store_true", help="只输出关键帧预览 PNG 目录，不需要配乐")
    arg = a.parse_args()
    need(arg.width >= 640 and arg.width % 32 == 0, "宽度取不小于 640 的 32 倍数")
    need(not arg.output.exists(), "输出路径已存在，请另存")
    need(arg.stills or arg.output.suffix.lower() == ".mp4", "成片使用 mp4 后缀")

    root = arg.story.resolve().parent
    cfg = json.loads(arg.story.read_text(encoding="utf-8-sig"))
    for k in ["project", "episode", "subtitle", "productLabel", "productName", "music", "early", "hero", "product"]:
        need(isinstance(cfg.get(k), str) and cfg[k].strip(), "缺文字或路径 " + k)
    need(isinstance(cfg.get("brand"), bool), "brand 使用布尔值")
    need(len(cfg["title"]) in (0, 3) and all(isinstance(j, str) and j for j in cfg["title"]), "标题分三行或留空")
    for key in ["product", "hero", "early"]:
        p = (root / cfg[key]).resolve()
        need(p.is_file(), "缺少素材: " + str(p))
        dims(p)
        cfg[key] = str(p)
    need(cfg["hero"] != cfg["early"], "初稿与成图不能是同一文件")
    need(1 <= len(cfg["shots"]) <= 12 and any(q.get("product") for q in cfg["shots"]),
         "需要至少一个独立产品展示镜头，最多 12 段")
    cfg["_root"] = str(root)

    W, H = arg.width, arg.width * 9 // 16
    segments, paths, total = build_timeline(cfg)
    segments.insert(0, dict(kind="intro", at=0, end=cfg["_intro"]))
    print("Seconds", round(total, 3), "Frames", round(total * arg.fps),
          "Paths", len(paths), "Segments", len(cfg["shots"]), flush=True)

    images = {cfg["early"]: Image.open(cfg["early"]),
              cfg["hero"]: Image.open(cfg["hero"]),
              cfg["product"]: Image.open(cfg["product"])}
    brands = []
    if cfg["brand"]:
        bdir = HERE / "brand"
        if bdir.is_dir():
            brands = [Image.open(p).convert("RGBA") for p in sorted(bdir.glob("*.png"))]
    bg = make_background(1920, 1080)
    scale = W / 1920

    def frame_at(t):
        return render_frame_scaled(cfg, bg, images, segments, paths, t, W, H, brands, scale)

    if arg.stills:
        marks = [1.2]
        for s in segments:
            if s["kind"] == "shot":
                marks.append(s["at"] + (s["end"] - s["at"]) * 0.51)
        marks.extend([total - 4.9, total - 1.5])
        arg.output.mkdir(parents=True)
        for t in marks:
            frame_at(min(t, total - 0.01)).save(arg.output / ("proof_%05d.png" % round(t * arg.fps)))
        print("预览帧已输出:", arg.output)
        return

    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    need(ff, "找不到 FFmpeg，请安装或设置 FFMPEG 环境变量")
    audio = (root / cfg["music"]).resolve()
    need(audio.is_file(), "请提供配乐混音: " + str(audio))
    probe = sp.run([ff, "-v", "error", "-i", str(audio), "-map", "0:a:0", "-ac", "1", "-ar", "8000",
                    "-t", str(total), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    need(len(probe) >= 16000 * (total - 0.08) and
         max((abs(i[0]) for i in struct.iter_unpack("<h", probe)), default=0) > 128,
         "混音短于成片或接近静音，先修正混音")

    arg.output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ff, "-v", "error", "-nostdin", "-y",
           "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
           "-framerate", str(arg.fps), "-i", "pipe:0",
           "-i", str(audio), "-map", "0:v", "-map", "1:a:0", "-t", str(total),
           "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:v", "libx264", "-threads", "8", "-preset", "veryfast", "-crf", "15",
           "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
           str(arg.output)]
    with sp.Popen(cmd, stdin=sp.PIPE) as p:
        try:
            for n in range(round(total * arg.fps)):
                p.stdin.write(frame_at(n / arg.fps).tobytes())
        finally:
            p.stdin.close()
        need(p.wait() == 0, "FFmpeg 合成失败")
    report = sp.run([ff, "-hide_banner", "-nostdin", "-i", str(arg.output), "-af", "ebur128=peak=true",
                     "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"],
                    capture_output=True).stderr.decode(errors="replace")
    print(report.split("Summary:")[-1][:414])
    print("成片已输出:", arg.output)


def render_frame_scaled(cfg, bg, images, segments, paths, t, W, H, brands, scale):
    """将基于 1920x1080 的版式等比缩放到目标宽度。"""
    im = render_frame(cfg, bg, images, segments, paths, t, 1920, 1080, brands)
    return im if W == 1920 else im.resize((W, H), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, sp.CalledProcessError) as e:
        sys.exit(str(e))

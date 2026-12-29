"""《镜湖天阙》30s 满屏纯净版：全画面铺满、无 UI/字幕/边框/装饰，
仅片头保留艺术书法标语「从白模至成品」，并保留多光标鼠标点击演示。
音乐沿用用户曲目卡点版 audio/mix.wav。
"""
import os
import sys
import json
import glob
import shutil
import argparse
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SKILL_SCRIPTS = Path(r"E:/hy3d/镜湖天阙/.codex/skills/codex-blender-large-scene/scripts")
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))
import film_win as FW

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build_shots"
FRAMES = ROOT / "frames"
SHOTS = ROOT / "shots_v2"
MUSIC = ROOT / "audio" / "mix.wav"
CALLIGRAPHY_FONT = ROOT / "fonts" / "ZhiMangXing-Regular.ttf"
W, H = 1792, 768
FPS = 30
DUR = 30.0
# 原《一入此阶,回首即劫》切点（90.9 BPM），用于把交互轨迹映射到新音乐时间轴
OLD_CUTS = [0.0, 2.64, 5.32, 10.60, 15.88, 18.52, 23.802, 30.0]
CUTS = list(OLD_CUTS)


def smooth(u):
    u = float(np.clip(u, 0.0, 1.0))
    return u * u * (3.0 - 2.0 * u)


def load_rgb(p):
    im = Image.open(p).convert("RGB")
    return im if im.size == (W, H) else im.resize((W, H), Image.Resampling.LANCZOS)


def wipe(left, right, u):
    """水平擦除：u=0 全左，u=1 全右；无边框无分割线。"""
    a = np.asarray(left, dtype=np.uint8)
    b = np.asarray(right, dtype=np.uint8)
    cut = int(round(W * (1.0 - float(np.clip(u, 0.0, 1.0)))))
    out = np.empty_like(a)
    out[:, :cut] = a[:, :cut]
    out[:, cut:] = b[:, cut:]
    return Image.fromarray(out, "RGB")


def slogan_layer():
    """纯艺术书法字「从白模至成品」，无印章、无红线、无衬底。"""
    s = "从白模至成品"
    lw, lh = 760, 130
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = ImageFont.truetype(str(CALLIGRAPHY_FONT), 62)
    # 浅暖白微错版勾边（深色古柱上仍可读）+ 浓墨主体
    d.text((10, 12), s, font=f, fill=(238, 230, 216, 125))
    d.text((8, 10), s, font=f, fill=(22, 23, 26, 250))
    return layer


def build_segments(cuts=None, boat_tail=False, boat_split=80):
    cuts = cuts or CUTS
    segs = []
    clay = load_rgb(BUILD / "m00_clay_full.png")
    final = load_rgb(BUILD / "l00_light_final.png")

    def files(d, pattern="*.png"):
        return [load_rgb(p) for p in sorted(glob.glob(str(Path(d) / pattern)))]

    segs.append(("intro", cuts[0], cuts[1], (clay, final)))
    segs.append(("seq", cuts[1], cuts[2], files(SHOTS / "01")))
    segs.append(("seq", cuts[2], cuts[3], files(SHOTS / "02")))
    segs.append(("seq", cuts[3], cuts[4], files(SHOTS / "03")))
    segs.append(("wipe", cuts[4], cuts[5], (load_rgb(BUILD / "m03_pbr_all.png"), final)))
    cam = files(SHOTS / "05")
    if boat_tail:
        # 真实 3D 推镜前段 + 朱帆行舟独占片尾并直接定格（无白模擦除回退）
        segs.append(("cam", cuts[5], cuts[6], cam[:boat_split]))
        segs.append(("cam", cuts[6], cuts[7], cam[boat_split:], {"ease_out": 0.55}))
    else:
        segs.append(("seq", cuts[5], cuts[6], cam, True))
        # 收尾：延长前一镜成品定镜至片尾，开头从中线对半扫成全成品，与片头呼应
        segs.append(("outro", cuts[6], cuts[7], (clay, final)))
    return segs


# 精修后的鼠标交互：每段 1 个光标、单次点击、落点对准真实构件，避免交叉乱跳
CLEAN_PATHS = [
    ("玉环", 0, [[2.84, 0.41, 0.22], [3.36, 0.41, 0.20, "snap"], [4.02, 0.41, 0.20]]),
    ("古柱", 1, [[4.14, 0.16, 0.44], [4.62, 0.16, 0.42, "tap"], [5.10, 0.16, 0.42]]),
    ("主殿", 2, [[5.60, 0.49, 0.39], [6.45, 0.49, 0.37, "snap"], [7.25, 0.49, 0.37]]),
    ("双瀑", 3, [[7.45, 0.34, 0.68], [8.25, 0.34, 0.66, "tap"], [8.95, 0.34, 0.66]]),
    ("朱帆", 4, [[9.15, 0.55, 0.79], [9.80, 0.55, 0.78, "tap"], [10.40, 0.55, 0.78]]),
    ("青岩", 5, [[10.90, 0.46, 0.28], [11.80, 0.46, 0.26, "tap"], [12.60, 0.46, 0.26]]),
    ("水光", 0, [[13.10, 0.62, 0.87], [14.00, 0.62, 0.86, "pull"], [14.90, 0.62, 0.86]]),
    ("天光", 1, [[16.18, 0.50, 0.13], [17.08, 0.50, 0.16, "pull"], [18.10, 0.50, 0.17]]),
]

LABEL_FONT = r"C:\Windows\Fonts\msyhbd.ttc"


def remap_time(t, old_cuts, new_cuts):
    """按镜头段分段线性映射交互时间，保证每个点击仍落在对应画面段内。"""
    for i in range(len(old_cuts) - 1):
        a, b = old_cuts[i], old_cuts[i + 1]
        if a <= t <= b or i == len(old_cuts) - 2:
            u = (t - a) / max(1e-6, b - a)
            return new_cuts[i] + u * (new_cuts[i + 1] - new_cuts[i])
    return t


def load_paths(old_cuts=None, new_cuts=None):
    old_cuts = old_cuts or OLD_CUTS
    new_cuts = new_cuts or CUTS
    out = []
    for tag, pen, pts in CLEAN_PATHS:
        rows = []
        for row in pts:
            r = list(row)
            if old_cuts != new_cuts:
                r[0] = round(remap_time(r[0], old_cuts, new_cuts), 3)
            rows.append(r)
        out.append(dict(role=tag, pen=pen, points=rows))
    return out


def draw_cursors(canvas, paths, t):
    """精简鼠标指针 + 一次点击波纹 + 简短标签，无其他 UI 装饰。"""
    active = []
    for p in paths:
        hit = FW.lerp_path(p["points"], t)
        if hit is None:
            continue
        x, y, event = hit
        if not (p["points"][0][0] - 0.22 <= t <= p["points"][-1][0] + 0.22):
            continue
        color = FW.CURSOR_COLORS[p["pen"] % len(FW.CURSOR_COLORS)]
        px, py = int(x * W), int(y * H)
        # 精致小箭头（0.78 倍）
        poly = [(px, py), (px, py + 20), (px + 5, py + 15), (px + 10, py + 24),
                (px + 14, py + 22), (px + 9, py + 13), (px + 16, py + 12)]
        active.append(("poly", poly, color))
        if event == "tap":
            active.append(("ring", (px, py, 9), color))
        elif event in ("pull", "snap"):
            active.append(("cross", (px, py), color))
        # 简短标签，仅在该光标生效时段显示
        lf = ImageFont.truetype(LABEL_FONT, 16)
        tw = ImageDraw.Draw(canvas).textbbox((0, 0), p["role"], font=lf)[2]
        bx = min(W - tw - 20, px + 16)
        by = max(10, py - 24)
        active.append(("label", (bx, by, tw, p["role"], lf), color))
        for row in p["points"]:
            if len(row) > 3:
                dt = t - row[0]
                if 0.0 <= dt <= 0.34:
                    u = dt / 0.34
                    r = 6 + 16 * FW.smooth(u)
                    active.append(("ripple", (row[1] * W, row[2] * H, r, u), color))
    if not active:
        return canvas
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for kind, data, color in active:
        if kind == "poly":
            ld.polygon(data, fill=(*color, 245), outline=(10, 10, 12, 220))
        elif kind == "ring":
            px, py, r = data
            ld.ellipse([px - r, py - r, px + r, py + r], outline=(*color, 200), width=2)
        elif kind == "cross":
            px, py = data
            ld.line([(px - 6, py - 6), (px + 6, py + 6)], fill=(*color, 200), width=2)
        elif kind == "label":
            bx, by, tw, role, lf = data
            ld.rounded_rectangle([bx - 5, by - 3, bx + tw + 5, by + 21],
                                 radius=4, fill=(18, 19, 22, 150))
            ld.text((bx, by), role, font=lf, fill=(*color, 255))
        elif kind == "ripple":
            px, py, r, u = data
            ld.ellipse([px - r, py - r, px + r, py + r],
                       outline=(*color, int(175 * (1.0 - u))), width=2)
    return Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")


def frame_at(t, segs, slogan, paths=None, outro_sweep=0.16, slogan_end=2.26):
    seg = next((s for s in segs if s[1] <= t < s[2]), segs[-1])
    kind, a, b, payload = seg[:4]
    smooth_seq = len(seg) > 4 and seg[4]
    u = (t - a) / max(1e-6, b - a)
    if kind == "intro":
        canvas = wipe(payload[0], payload[1], 0.12 + 0.76 * smooth(u))
    elif kind == "wipe":
        canvas = wipe(payload[0], payload[1], smooth(u))
    elif kind == "outro":
        # 与片头同机位中线对半收束为全成品，余下时长从容定格成品
        v = 0.5 + 0.5 * smooth(u / max(0.01, outro_sweep))
        canvas = wipe(payload[0], payload[1], v)
    elif kind == "cam":
        # 真实 3D 镜头帧间线性插值；末尾可缓停定格
        opts = seg[4] if len(seg) > 4 and isinstance(seg[4], dict) else {}
        uu = u
        span = max(1e-6, b - a)
        eo = float(opts.get("ease_out", 0.0))
        if eo > 0.0 and u > 1.0 - eo / span:
            t0 = 1.0 - eo / span
            uu = t0 + (1.0 - t0) * smooth((u - t0) / (1.0 - t0))
        pos = uu * (len(payload) - 1)
        i0 = min(len(payload) - 1, int(pos))
        i1 = min(len(payload) - 1, i0 + 1)
        frac = pos - i0
        canvas = (payload[i0] if (i0 == i1 or frac < 0.02)
                  else Image.blend(payload[i0], payload[i1], frac))
    elif kind == "seq":
        if smooth_seq:
            # 真实 3D 推镜拉长时，在相邻渲染帧间线性插值，避免 30fps 输出出现跳帧
            pos = u * len(payload)
            i0 = min(len(payload) - 1, int(pos))
            i1 = min(len(payload) - 1, i0 + 1)
            frac = pos - i0
            canvas = (payload[i0] if (i0 == i1 or frac < 0.02)
                      else Image.blend(payload[i0], payload[i1], frac))
        else:
            idx = min(len(payload) - 1, int(u * len(payload)))
            canvas = payload[idx]
    else:
        canvas = payload

    # 仅片头显示艺术书法标语，左上方内侧
    if t < slogan_end:
        reveal = smooth(t / 0.46)
        fade_start = max(0.05, slogan_end - 0.38)
        alpha = smooth(t / 0.14) * (1.0 - smooth((t - fade_start) / 0.38))
        if alpha > 0.001 and reveal > 0.001:
            cut = max(1, round(slogan.width * reveal))
            crop = slogan.crop((0, 0, cut, slogan.height))
            cw = max(1, round(crop.width * 1.02))
            crop = crop.resize((cw, crop.height), Image.Resampling.LANCZOS)
            crop.putalpha(crop.getchannel("A").point(lambda v: round(v * alpha)))
            canvas = canvas.convert("RGBA")
            canvas.alpha_composite(crop, (56, 46))
            canvas = canvas.convert("RGB")
    if paths:
        canvas = draw_cursors(canvas, paths, t)
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path)
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--music", type=Path, default=MUSIC)
    ap.add_argument("--cuts", type=str, default=",".join(str(x) for x in OLD_CUTS))
    ap.add_argument("--outro-sweep", type=float, default=0.16)
    ap.add_argument("--slogan-end", type=float, default=2.26)
    ap.add_argument("--boat-tail", action="store_true",
                    help="朱帆行舟画面独占片尾并直接定格，不做白模擦除收束")
    ap.add_argument("--boat-split", type=int, default=80)
    arg = ap.parse_args()
    cuts = [float(x) for x in arg.cuts.split(",")]
    if len(cuts) != 8:
        raise ValueError("cuts 需要 8 个时间点")
    segs = build_segments(cuts, arg.boat_tail, arg.boat_split)
    slogan = slogan_layer()
    paths = load_paths(OLD_CUTS, cuts)
    if arg.stills:
        arg.output.mkdir(parents=True, exist_ok=True)
        for t in (1.2, 3.4, 6.45, 11.8, 17.1, 21.0, 24.2, 25.6, 29.4):
            frame_at(t, segs, slogan, paths, arg.outro_sweep, arg.slogan_end).save(
                arg.output / ("t_%04.1f.png" % t))
        print("STILLS_OK", arg.output)
        return
    total = round(DUR * FPS)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y",
           "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
           "-framerate", str(FPS), "-i", "pipe:0",
           "-i", str(arg.music), "-map", "0:v", "-map", "1:a:0", "-t", str(DUR),
           "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:v", "libx264", "-threads", "8", "-preset", "veryfast", "-crf", "15",
           "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
           str(arg.output)]
    arg.output.parent.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
        for n in range(total):
            p.stdin.write(frame_at(n / FPS, segs, slogan, paths,
                                   arg.outro_sweep, arg.slogan_end).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("FFmpeg 合成失败")
    print("FULLFRAME_DONE", arg.output, "FRAMES", total, "DUR", DUR,
          "CUTS", cuts, "MUSIC", arg.music, flush=True)


if __name__ == "__main__":
    main()

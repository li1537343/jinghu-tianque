"""《镜湖天阙》30s 音乐卡点分镜：白模 -> 逐件落位 -> 材质 -> 灯光 -> 成品。
画面切点对齐《一入此阶,回首即劫》90.9 BPM 小节线 / 强拍：
0 / 2.64 / 5.32 / 10.60 / 15.88 / 18.52 / 23.802 / 26.442 / 30.000
"""
import os
import json
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, "build_shots")
FRAMES = os.path.join(ROOT, "frames")
SHOTS = os.path.join(ROOT, "shots_v2")
EARLY = os.path.join(BUILD, "m00_clay_full.png")
HERO = os.path.join(BUILD, "l00_light_final.png")
PRODUCT = os.path.join(ROOT, "stills", "product_parts.png")

# 段 1-4：建造序列逐帧复制到独立镜头目录（同名覆盖，不做批量删除）
build_groups = {
    "01": ["b00", "b01", "b02", "b03"],
    "02": ["b04", "b05", "b06", "b07", "b08", "b09", "b10"],
    "03": ["m00_clay_full", "m01_stone", "m02_arch", "m03_pbr_all"],
    "04": ["l00_light_final"],
}
for tag, names in build_groups.items():
    d = os.path.join(SHOTS, tag)
    os.makedirs(d, exist_ok=True)
    for i, name in enumerate(names, 1):
        shutil.copy2(os.path.join(BUILD, name + ".png"), os.path.join(d, "%02d_%s.png" % (i, name)))

# 段 5：三维镜头巡览，从 145 帧真实动画中均匀抽取 128 帧（5.282s，约 24fps）
d5 = os.path.join(SHOTS, "05")
os.makedirs(d5, exist_ok=True)
for i, idx in enumerate([round(1 + k * 144 / 127) for k in range(128)], 1):
    shutil.copy2(os.path.join(FRAMES, "f_%04d.png" % idx), os.path.join(d5, "f_%04d.png" % i))

# 段 6：拆件原图对照（右侧定镜总览）
d6 = os.path.join(SHOTS, "06")
os.makedirs(d6, exist_ok=True)
shutil.copy2(HERO, os.path.join(d6, "final.png"))


def rescale_tracks(tracks, old_sec, new_sec):
    k = new_sec / old_sec
    out = []
    for tr in tracks:
        rows = []
        for row in tr["points"]:
            r = list(row)
            r[0] = round(r[0] * k, 3)
            rows.append(r)
        out.append({"tag": tr["tag"], "points": rows})
    return out


story = {
    "project": "镜湖天阙",
    "episode": "03",
    "title": [],
    "slogan": "从白模至成品",
    "sloganFont": "fonts/ZhiMangXing-Regular.ttf",
    "subtitle": "白模起形    /    逐件落位    /    材质回灌    /    灯光成片",
    "brand": False,
    "music": "audio/mix.wav",
    "introSeconds": 2.64,
    "tailSeconds": 3.558,
    "early": EARLY,
    "hero": HERO,
    "product": PRODUCT,
    "productName": "拆件原图 · 混元 3D 输入",
    "productLabel": "A01 玉环  /  A02 楼阁  /  A03 刻纹石柱  /  P01 朱帆",
    "shots": [
        {
            "name": "白模起形",
            "note": "从空镜湖与近礁白模起笔，先落苍璧玉环，再立十四根通天古柱定尺度。（多光标为预演）",
            "seconds": 2.68,
            "frames": "shots_v2/01/*.png",
            "tracks": rescale_tracks([
                {"tag": "玉环", "points": [[0.15, 0.50, 0.46], [0.95, 0.50, 0.44, "snap"], [1.70, 0.50, 0.45]]},
                {"tag": "古柱", "points": [[0.55, 0.16, 0.34], [1.25, 0.16, 0.32, "tap"], [1.85, 0.84, 0.34]]}
            ], 2.0, 2.68)
        },
        {
            "name": "逐件落位",
            "note": "石台、栈道、主殿与四阁依次入位，东西双瀑、远山松屿与一叶朱帆逐步齐备。（多光标为预演）",
            "seconds": 5.28,
            "frames": "shots_v2/02/*.png",
            "tracks": rescale_tracks([
                {"tag": "主殿", "points": [[0.20, 0.48, 0.56], [1.10, 0.47, 0.52, "snap"], [2.20, 0.48, 0.50]]},
                {"tag": "双瀑", "points": [[0.90, 0.34, 0.56], [1.90, 0.62, 0.58, "pull"], [3.00, 0.50, 0.64]]},
                {"tag": "朱帆", "points": [[1.60, 0.56, 0.75], [2.55, 0.57, 0.76, "tap"], [3.30, 0.58, 0.77]]}
            ], 3.5, 5.28)
        },
        {
            "name": "材质回灌",
            "note": "全白模逐组还原原厂 PBR：青岩裂纹、古木重檐、镜湖倒影与玉泉水帘依次显色。（多光标为预演）",
            "seconds": 5.28,
            "frames": "shots_v2/03/*.png",
            "tracks": rescale_tracks([
                {"tag": "青岩", "points": [[0.18, 0.50, 0.42], [1.05, 0.50, 0.40, "tap"], [2.10, 0.50, 0.44]]},
                {"tag": "水光", "points": [[0.65, 0.50, 0.80], [1.55, 0.50, 0.78, "pull"], [2.30, 0.50, 0.82]]}
            ], 2.5, 5.28)
        },
        {
            "name": "灯光起雾",
            "note": "恢复破晓主光、逆光岚与天幕云隙，雾气从镜湖水面抬升，成品定光。（多光标为预演）",
            "seconds": 2.64,
            "frames": "shots_v2/04/*.png",
            "from": os.path.join(BUILD, "m03_pbr_all.png"),
            "tracks": rescale_tracks([
                {"tag": "天光", "points": [[0.20, 0.50, 0.14], [1.00, 0.50, 0.20, "pull"], [1.75, 0.50, 0.24]]}
            ], 2.0, 2.64)
        },
        {
            "name": "三维镜头巡览",
            "note": "真 3D 主镜头推轨与朱帆行舟：玉环内壁、双瀑飞沫与镜湖倒影在运动中成立。",
            "seconds": 5.282,
            "frames": "shots_v2/05/*.png"
        },
        {
            "name": "拆件原图对照",
            "note": "A01 玉环、A02 楼阁、A03 石柱、P01 朱帆四张主视与混元 3D 原厂 PBR 装配核对。",
            "seconds": 2.64,
            "frames": "shots_v2/06/*.png",
            "product": True
        }
    ]
}

out = os.path.join(ROOT, "story.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(story, f, ensure_ascii=False, indent=2)
print("STORY_WRITTEN", out, "SHOTS", len(story["shots"]),
      "TOTAL", round(story["introSeconds"] + sum(s["seconds"] for s in story["shots"]) + story["tailSeconds"], 3))

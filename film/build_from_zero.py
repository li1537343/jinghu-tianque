"""《镜湖天阙》从 0 到 1 建造过程逐帧渲染（真 3D、同机位、不改源工程）。
阶段：白模起形 -> 逐件落位 -> 材质回灌 -> 灯光起雾 -> 成品定镜。
所有显隐与材质切换都在内存中完成，不保存修改 JadeGate_Film.blend。
"""
import bpy
import os
import time

BLEND = r"E:/hy3d/镜湖天阙/JadeGate_Film.blend"
OUT = r"E:/hy3d/镜湖天阙/film/build_shots"
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=BLEND)
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.samples = 2
s.cycles.use_denoising = True
s.render.resolution_x = 1792
s.render.resolution_y = 768
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.color_mode = 'RGB'
s.render.image_settings.compression = 15
s.frame_set(1)  # 固定主镜头起始机位，保证同机位前后对照

HIDDEN = {'原始合体模型  |  Hy3D · 备选'}  # 工程内默认隐藏的备选整环，保持隐藏
MESH = {ob.name: ob for ob in bpy.data.objects if ob.type == 'MESH'}
ALL_MESH = [ob for ob in MESH.values() if ob.name not in HIDDEN]
ALL_VISIBLE_NAMES = [ob.name for ob in ALL_MESH]

# ---------- 构件分组 ----------
G_GROUND = ['镜湖 · 水面', '岸线 · 近礁']
G_RING = ['苍璧 | A01 · 裂隙玉环']
G_PILLAR_W = ['西柱  |  A03']
G_PILLARS = [n for n in MESH if n.startswith('镇水石柱  |  ')]
G_TERRACE = ['石台 · 出挑山岩', '木栈道 · 踏步与廊架', '铜饰 · 扶栏']
G_TEMPLE_MAIN = ['临渊阁 · 主殿 | A02']
G_TEMPLES = ['鸣泉阁', '听瀑亭', '云亭', '松风亭', '偏殿', '琥珀 · 窗棂与檐灯']
G_CASCADE_W = [n for n in MESH if n.startswith('西瀑 · ')]
G_CASCADE_E = [n for n in MESH if n.startswith('东瀑 · ')]
G_MOUNTAINS = ['雪脊 · 极远山', '危峰 · 北岭', '临水 · 断崖',
               '松屿 · 东西两岸', '古松 · 枝干', '古松 · 松冠']
G_BOAT = ['一叶朱帆  |  P01', '舟尾 · 波痕', '舟尾 · 碎银']

# 逐件落位顺序（只涉及几何体）
BUILD_ORDER = [
    G_GROUND, G_RING, G_PILLAR_W, G_PILLARS, G_TERRACE,
    G_TEMPLE_MAIN, G_TEMPLES, G_CASCADE_W, G_CASCADE_E,
    G_MOUNTAINS, G_BOAT,
]
BUILD_STEPS = []
_acc = []
for grp in BUILD_ORDER:
    _acc = _acc + list(grp)
    BUILD_STEPS.append(list(_acc))

# 材质回灌分组（与几何分组对齐）
M_STONE = G_RING + G_PILLAR_W + G_PILLARS + G_TERRACE + ['岸线 · 近礁'] + G_MOUNTAINS[:3]
M_ARCH = [G_TEMPLE_MAIN] if False else [G_TEMPLE_MAIN[0]] + G_TEMPLES + ['石台 · 出挑山岩', '木栈道 · 踏步与廊架', '铜饰 · 扶栏']
M_WATER = ['镜湖 · 水面'] + G_CASCADE_W + G_CASCADE_E + G_BOAT + ['松屿 · 东西两岸', '古松 · 枝干', '古松 · 松冠']

# ---------- 白模材质 ----------
clay = bpy.data.materials.new("Clay_White_FromZero")
clay.use_nodes = True
bsdf = clay.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.78, 0.78, 0.76, 1.0)
bsdf.inputs["Roughness"].default_value = 0.82
bsdf.inputs["Metallic"].default_value = 0.0

world = s.world
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
orig_bg_color = tuple(bg.inputs['Color'].default_value)
orig_bg_strength = float(bg.inputs['Strength'].default_value)
SKYLIGHT = bpy.data.objects.get('远天 · 云隙 | Skylight')


def set_clay(names):
    for n in names:
        ob = MESH.get(n)
        if not ob:
            continue
        for sl in ob.material_slots:
            sl.link = 'OBJECT'
            sl.material = clay


def restore_mat(names):
    for n in names:
        ob = MESH.get(n)
        if not ob:
            continue
        for sl in ob.material_slots:
            sl.link = 'DATA'


def neutral_env():
    bg.inputs['Color'].default_value = (0.62, 0.64, 0.66, 1.0)
    bg.inputs['Strength'].default_value = 0.35
    if SKYLIGHT:
        SKYLIGHT.hide_render = True


def final_env():
    bg.inputs['Color'].default_value = orig_bg_color
    bg.inputs['Strength'].default_value = orig_bg_strength
    if SKYLIGHT:
        SKYLIGHT.hide_render = False


def show_only(names):
    vis = set(names)
    for ob in ALL_MESH:
        ob.hide_render = ob.name not in vis


def render(tag):
    out = os.path.join(OUT, tag + ".png")
    s.render.filepath = out
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print("BUILT", tag, "sec", round(time.time() - t0, 2), flush=True)


# ---------- 阶段 A / B：白模起形 + 逐件落位 ----------
neutral_env()
set_clay(list(MESH.keys()))
for i, visible in enumerate(BUILD_STEPS):
    show_only(visible)
    render("b%02d" % i)

# ---------- 阶段 C：材质逐级回灌（全白模 -> 石木 -> 水瀑 -> 全材质） ----------
show_only(ALL_VISIBLE_NAMES)
render("m00_clay_full")
restore_mat(M_STONE)
render("m01_stone")
restore_mat(M_ARCH)
render("m02_arch")
restore_mat(M_WATER)
render("m03_pbr_all")

# ---------- 阶段 D：灯光与雾气（恢复天幕云隙与原世界天光） ----------
final_env()
render("l00_light_final")

print("BUILD_DONE", len(BUILD_STEPS) + 5, "frames", flush=True)

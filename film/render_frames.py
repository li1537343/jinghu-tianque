"""渲染《镜湖天阙》JadeGate_Film.blend 的真实 3D 动画帧。
原始 288 帧 @24fps，按每 2 帧取 1 帧输出（等效 12fps 播放、12 秒时长不变），
末尾补第 288 帧，共 145 帧。保持原分辨率 1792x768，Cycles GPU 2spp + 降噪，
原厂 PBR 贴图与灯光动画不做任何改动。
"""
import bpy
import time
import os

BLEND = r"E:/hy3d/镜湖天阙/JadeGate_Film.blend"
OUT = r"E:/hy3d/镜湖天阙/film/frames"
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

frames = list(range(1, 289, 2))
if frames[-1] != 288:
    frames.append(288)

t_all = time.time()
for idx, f in enumerate(frames, 1):
    out = os.path.join(OUT, "f_%04d.png" % idx)
    if os.path.isfile(out) and os.path.getsize(out) > 100000:
        print("SKIP", idx, f, flush=True)
        continue
    s.frame_set(f)
    s.render.filepath = out
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print("RENDER", idx, "src_frame", f, "sec", round(time.time() - t0, 2),
          "elapsed", round(time.time() - t_all, 1), flush=True)

print("DONE_FRAMES", len(frames), "TOTAL_SEC", round(time.time() - t_all, 1), flush=True)

# 《镜湖天阙》—— 从白模至成品（30 秒真 3D 建造演绎）

使用工程内技能包 `codex-blender-large-scene`（Windows 版）制作：以 Blender 5.3 真 3D 场景与混元 3D 原厂 PBR 资产为基础，演绎「白模 → 逐件落位 → 材质 → 灯光 → 成品」全过程，并按用户曲目卡点剪辑为 30 秒成片。

## 最终交付（定稿）

- `deliverables/镜湖天阙_成片_云海仙雾版.mp4` — **定稿版**，1792×768 / 30fps / 900 帧 / 30.000s / H.264 + AAC 48kHz 立体声。
  主音轨为《云海仙雾,天阶万路,此去不问归途》前 30 秒（115.4 BPM，每小节 2.0796s），仅加 0.18s 淡入与 0.80s 淡出，未叠加人工音效；书法标语「从白模至成品」只在片头 2.05s 显示，配精简单光标点击，无其他界面装饰。
  最终切点：`0 / 2.184 / 5.719 / 9.358 / 12.582 / 17.262 / 21.842 / 30.000` 秒；朱帆行舟段（真实动画第 81–128 帧）占 `21.842→30.000` 共 8.158s，末尾 0.55s 缓停定格，不再有白模擦除回退。
- `deliverables/镜湖天阙_成片.mp4` — 保留版：1600×900 / 30fps / 30s，配《一入此阶,回首即劫》90.9 BPM 卡点，带完整版式与 UI。
- `deliverables/镜湖天阙_成片_全画面版.mp4` — 满屏纯净版：1792×768 / 30fps / 30s，同一曲目，只有书法标语与鼠标点击。
- `deliverables/主帧_*.png` — 白模、成品、中线一半白模一半成品、全画面鼠标点击等关键帧。

## 目录结构

```
README.md                          本说明
README_工程说明.txt                完整工程说明（含制作链路与历史版本）
.codex/skills/codex-blender-large-scene/   工程内技能包（19 项）
assets/                            拆件主视 A01 玉环 / A02 楼阁 / A03 石柱 / P01 朱帆及设定图
deliverables/                      三版成片与主帧
film/*.py                          可重编脚本（建造序列、音乐分析、成片合成、分镜编排）
film/story.json                    分镜数据契约（brand=false）
film/fonts/                        志莽行书等书法字体
film/audio/                        卡点音轨 mix.wav / mix_cloud.wav 与拍点分析结果
film/build_shots/                  16 张从零建造同机位阶段帧（b00~b10 / m00~m03 / l00）
film/stills/product_parts.png      拆件主视拼版
```

## 复现方式

1. 本机 Blender 5.3 打开 `JadeGate_Film.blend`（未入库，见下方说明），运行 `film/build_from_zero.py` 生成 `film/build_shots/` 的 16 张同机位阶段帧；运行 `film/render_frames.py` 渲染真实 3D 动画帧。
2. 用 `film/analyze_music.py <音频路径> <输出json>` 分析曲目 BPM、拍点与小节线，据此确定画面切点。
3. 运行 `film/film_fullframe.py <输出.mp4> --music <音轨> --cuts <8个切点> --boat-tail --boat-split 80 --slogan-end 2.05` 合成 30 秒满屏成片。默认参数可完整复现保留版。

定稿版对应命令：

```bash
python film/film_fullframe.py deliverables/镜湖天阙_成片_云海仙雾版.mp4 \
  --music film/audio/mix_cloud.wav \
  --cuts "0.0,2.184,5.719,9.358,12.582,17.262,21.842,30.0" \
  --boat-tail --boat-split 80 --slogan-end 2.05
```

## 未入库的大型原始资产

以下文件体积超过 GitHub 单文件 100MB 限制或属于中间缓存，保留在本机原工程目录 `E:/hy3d/镜湖天阙/`：

- `JadeGate_Film.blend` / `JadeGate.blend`（各约 355MB，Blender 5.3 / Cycles GPU / 1792×768 / 288 帧 @24fps，内置 15 张 4096 PBR 贴图）
- 5 个混元 3D 原厂 GLB（59–72MB 各）
- `film/frames/`（145 张真实 3D 动画帧）、`film/shots_v2/`（分镜帧）、`film/shots/`、`film/proof_*` 系列目录、`film/check/`（中间预览与核对帧）
- 用户本地音乐源文件 `D:/系类/*.m4a`（版权曲目不入库，仅保留工程生成的卡点音轨）

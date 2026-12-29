# 自有云函数拆件与生图（Windows）

## 云函数真值

- 环境：`cloud1-d0gwnfk4q9e2898f0`（小程序成长计划免费资源包，生图按张计，到期 2027-05-28；项目不沿用历史额度）。
- 默认函数：`charRefGen`（Nodejs20.19，超时 900s），源码在 `E:\ty\工作\梦现漫剧\小峰和小颖的日常\cloudfunctions\charRefGen\`，可用 `TCB_FUNC_DIR` 覆盖。
- 实现：`wx-server-sdk` 的 `cloud.ai().createImageModel('cloudbase')` + `hy-image-v3.5-preview`，`messages` 协议。
- **踩坑（必须遵守）**：
  1. 只能用 `wx-server-sdk` 的 `cloud.ai()`，不能用 `@cloudbase/node-sdk` 的 `app.ai()`；后者 client credential 走网关会 `INVALID_CREDENTIALS` / 404。
  2. provider 固定 `cloudbase`，模型 `hy-image-v3.5-preview`，参数用 `messages`（不是顶层 `prompt` 字段）。
  3. 图生图需把参考图放进函数目录，随代码一起部署；函数用 `path.basename` 防穿越并读 `__dirname` 转 base64 data URL。
  4. 返回 `res.choices[0].delta.image.url`，**有效期约 12 小时**，拿到后立刻下载到本地持久化。
  5. 偶发 `request timeout`（15s）是排队，重试即可，不重复扣张数。
  6. 禁止内置 ImageGen、即梦 CLI 与 Seed3D 付费接口；单环境凭据不能在本地直调云函数，必须由 WorkBuddy 通过 CloudBase MCP 执行。

## 调用契约

```json
{"prompt": "单件拆件主视提示词", "size": "1024x1024", "refImage": "ref_male.jpg"}
```

多图用 `"refImages": ["a.jpg", "b.png"]`；纯文生图省略 `refImage` / `refImages`。`size` 默认 `1024x1024`，需要横幅或竖幅时按模型支持规格显式传。

调用方式（由 WorkBuddy 执行）：

```
manageFunctions(action="invokeFunction", functionName="charRefGen",
  envId="cloud1-d0gwnfk4q9e2898f0", params=<上述 JSON>)
```

本地 `scripts/cloud_gen.py` 负责三步，不保存凭据、不直接联网生成：

```bash
python <技能目录>/scripts/cloud_gen.py init plan.json
python <技能目录>/scripts/cloud_gen.py prepare plan.json A01 --view front --ref ref_male.jpg
# WorkBuddy 执行 prepare 输出的 invoke 参数，取回 url 后：
python <技能目录>/scripts/cloud_gen.py save plan.json A01 front "<url>" "images/A01_front.png"
python <技能目录>/scripts/cloud_gen.py status plan.json
```

`save` 会校验 PNG/JPEG 文件头、写入 `images[].file`、把 `review` 置为 `pending` 并追加一条 `jobs` 记录。只有打开图核对后，才把 `review` 改为 `pass`。

## 逐件拆图

示例编号可按场景调整：A01 主楼，A02 单片瓦，A03 斗栱，W01 近景断桩，R01 左岸主岩，L01 朱鲤灯，H01 看客，P01 产品。列出相互遮挡部分各自的完整边界。可见面要对照原图，背面补全标为推断。

**主视提示词写法**：

> 只取参考图中左前方那根断木柱。保留柱头缺口、扭曲方向、节疤位置、下粗上细比例和右侧榫孔。补全被树根挡住的柱脚。单件完整、近正交三分之四视角，浅灰均匀底，四周留足边距，柔和中性散射光，真实纤维和断面。没有树根、环境、支架、投影、说明文字或拼贴。

- 图生图锚点：把设定图或已验主视图压缩后放进 `charRefGen` 函数目录，用 `--ref <文件名>` 引用；函数名和文件名只写 basename，不带路径。
- 第二角度以主视图为参考，明确转动轴、相机方向和固定特征。每张只有一个视角。
- 独立输出颜色、粗糙度或高度参考图时确保投影一致；生成图只作参考，最终法线、曲率与遮蔽优先从网格烘焙。
- 真实商品的标签、商标与包装文字使用用户原文件和精确 UV，不能靠重绘猜字。

**验图**：看缩略总览查漏件，再打开单张检查边界完整、比例、厚度、方向、背景污染、烘入高光、视角一致性和参考侧的细节。长梁先核对长宽比，调整画布留白或拆为有榫口的段，禁止横向压扁。合格后填入 `images` 项的 `file`、`view`、`review` 和具体 `note`。需返工的版本移入历史记录。

## 图生 3D（混元 3D 免费额度）

已实测跑通的完整链路：**透明底拆件图 → 混元 3D 高模生成 → GLB → Blender 组装**。这是《石门仙阙》从「程序化雕刻不像」转向「像原图」的关键，非标准古建、雕花石柱、悬空楼阁、小舟都必须走这一步。

1. **先抠透明底**：图生 3D 对「单主体、透明/纯色底、轮廓完整」效果最好；带背景会把背景一起建成实体。本地 `cutout_parts.py` 做法：四边采样拟合背景渐变 → RGB 色差软阈值出 alpha → 右下角「AI生成」水印（中性灰且偏亮）置零 → 边缘去灰污染；石门大洞、楼阁栏杆空隙、帆船细索都要透空。输出到 `images_cutout/`，用棋盘格 `_preview.png` 目视验收。全程本地 Pillow + numpy，不联网、不消耗生图额度。
2. **上传生成**：打开 `https://3d.hunyuan.tencent.com/studio/creation/model/high`，用户扫码登录（AI 不代登录）。选「几何生成 / 高模生成」→ 上传 `images_cutout/<ID>_front.png` → 不改参数 → 「立即生成」→ 等待 3–6 分钟 → 下载 **GLB**。每日有免费次数（官方口径 5 次/天，部分入口 20 次/天）。
3. **归档与验模**：浏览器下载文件名形如 `20261225202224_5f38cbdc.glb`，复制到 `models_hy3d/<ID>_<名称>.glb`；用 `audit.py --glb` 出 front/angle/back/checker 四视图，或用 Python 读 GLB JSON chunk 查 `bbox/面数/材质/贴图数`。实测四件均为约 200 万面 PBR GLB（石门 68 MB）。
4. **下载路径坑**：浏览器下载目录可能是中文路径，桌面自动化通道与 Bash 视图不一致时，用 `Ctrl+J` → 「在文件夹中显示」→ 在资源管理器里复制粘贴到制作目录，再用命令行核对文件确实存在。
5. **备选免费站**（混元额度用尽时）：`https://huggingface.co/spaces/microsoft/TRELLIS.2`（免费免注册、GLB、需梯子）、`https://tripo3d.com/`（每日刷新积分）、`https://www.meshy.ai/`（每月 100 积分，免费产出 CC BY 4.0）、`https://www.3daistudio.com/ImageTo3D`（同图切多引擎横向比）、`https://trellis3d.co/`、`https://mint.gg/`。单图看不到背面，石门这类前后都要成立的优先混元 3D 或多视图通道。

## 程序化建模（仅用于环境件）

云函数生成的拆件主视图仍是造型真值；GLB 之外的环境体块（水面、雾层、天光光束、远山、瀑布、前景岩、木栈）在 Blender 中按真实尺寸做程序化网格、白模对齐与程序化 PBR。重复物件按实例管理，单独调整磨损与色差；`mode` 取 `reuse`（复用 GLB）或 `procedural`（写明构造方法）。在 `plan.json` 的 `assets[].model` 填入 GLB 路径，沿用 `audit.py` 验模流程。

**保底方案**：若某些件实在无图生 3D 条件，可用「正交相机 + 世界单位=原图像素 + 投影 UV / 分层实体」做视觉 1:1 还原（正面机位 MAE ~1/255），但必须明确标注这是视觉还原而非真 3D 资产，换机位纹理会滑动。

## 清单说明

所有路径相对 `plan.json` 所在目录，也可用绝对路径。`reference` 填场景参考图，没有独立设定图时填产品图。`product` 可留空。`dimensions` 写真实尺寸或说明推断依据。`placement` 写画面分区和比例。`contacts` 写接缝、支撑位置或悬挂方式。已验模型填 `model`、`mesh_review` 和 `mesh_note`。程序件在工程中核对。记录原始资产来源。

`jobs` 每次生成一项：`{"submitId":"cb-xxxx","state":"settled","actual":0,"envId":"cloud1-d0gwnfk4q9e2898f0","function":"charRefGen","asset":"A01","view":"front"}`。`actual: 0` 表示不扣 WorkBuddy 积分，实际张数按 CloudBase 资源包统计。`plan.py` 只检查结构、文件头、人工记录与金额，不联网、不生成、不代替授权。非零退出时按清单修正。没有需要拆图的任务可以直接跳过整套清单。

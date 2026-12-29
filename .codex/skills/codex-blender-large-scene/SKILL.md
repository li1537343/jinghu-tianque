---
name: codex-blender-large-scene
description: 在 Windows 上把场景设定图或产品图做成可编辑的 Blender 大场景、灯光渲染和带配乐的过程演绎动画。拆件与生图默认调用用户自有 CloudBase 云函数（charRefGen / hy-image-v3.5-preview），图生 3D 走用户已登录的混元 3D 免费额度生成 PBR GLB 再回 Blender 组装，大场景雾气可选 UE5 通道，不使用内置生图或即梦/Seed3D 付费接口。适用于「Codex 控制 Blender 做大场景」「按鱼灯古楼或牵丝殿的方式做」或用已有 Blender 工程制作多光标预演、产品展示与前后对比。
---

# Codex 控制 Blender 做大场景（Windows · 自有云函数版）

用中文沟通。以用户当前提供的产品、设定图、已有工程和交付范围为准。作品要能经得起同机位对照、局部放大和打开工程检查。

**硬性约束（不可绕过）**：
- 所有图片生成/编辑一律走用户自己的腾讯云函数，**禁止调用内置生图（ImageGen）**，也不走即梦 `dreamina-canvas-cli` 或 Seed3D 付费接口。
- 云函数环境 `cloud1-d0gwnfk4q9e2898f0`，拆件/参考图生成默认函数 `charRefGen`（`wx-server-sdk` + `cloud.ai().createImageModel('cloudbase')`，模型 `hy-image-v3.5-preview`）。
- 图生 3D 走用户已登录的**腾讯混元 3D 免费额度**（`https://3d.hunyuan.tencent.com/studio/creation/model/high`），下载 GLB 后回 Blender 组装；不调用内置 3D 生成，不消耗 WorkBuddy 积分。需扫码登录的环节由用户完成，不尝试代登录。
- 凭据不落盘、不写入源包；云函数调用由 WorkBuddy 通过 CloudBase MCP 的 `manageFunctions(action="invokeFunction")` 执行，本地脚本只做准备与结果归档。

## Windows 工具链

命令示例以 Git Bash / PowerShell 均可执行为原则，脚本统一用 `python`（不是 `python3`）：

| 用途 | 探测与默认 |
| --- | --- |
| Python | `python`，3.10+，需 Pillow / numpy / requests |
| Blender | 本机实测可用：`D:\wed\blender53\Blender\blender.exe`（Blender 5.3.0，支持 `-b` 后台脚本）；**5.3 已不识别 `-noaudio`**，命令中不要带该参数 |
| FFmpeg | `ffmpeg`（PATH 或环境变量 `FFMPEG`），用于试渲合成与成片编码 |
| Node | `node`（保留原 `assets/mg` 动效资源与许可证时用） |
| 字体 | `C:\Windows\Fonts\msyh.ttc`（微软雅黑），无需 macOS 苹方与 Swift |
| 云函数源码目录 | 默认 `E:\ty\工作\梦现漫剧\小峰和小颖的日常\cloudfunctions\charRefGen`，可用环境变量 `TCB_FUNC_DIR` 或 `--func-dir` 覆盖 |

## 确定起点

- 新场景默认依次做拆图、验图、建模、验模、搭景、材质、灯光、渲染和配乐演绎。多张独立设定图按用户顺序逐景完成，先解决当前场景的关键偏差。
- 有工程时先复制工程，检查相机、集合、贴图、早期试渲和现有成图。仅要求动画、换音乐、改标题或修局部时复用已有结果，直接进入所需环节。
- 区分设定图、产品原图、初稿、最终渲染。单独的产品图是外形和品牌真值。纯环境项目可用核心道具的独立渲染作展示图，说明其来源。原画不能充当三维成图。
- 先从现有资料确定场景名、主物、输出画幅、风格、配乐和预算。确实缺少身份依据、产品图或付费授权时才追问。先做本地可做部分。

## 图和模型

按 [自有云函数拆件与归档](references/cloud_gen.md) 执行。先分析透视、轮廓、材质和明暗，把独特物件逐个编号，连影响轮廓的石块和断木也列入。每个物件用**单件主视图**出图，同一物件的其他角度回引已验主视图做图生图。

1. 在制作目录用 `python <技能目录>/scripts/cloud_gen.py init plan.json` 创建清单，填入真实条目。保留失败版与修改理由。每轮实际打开图核对，先完成当前场景全部拆件图的检查，再开始建模。多角度有冲突先修图。
2. 拆件图由 `charRefGen` 生成：**写好提示词并准备参考图 → 用 `cloud_gen.py prepare` 生成 `invokeFunction` 参数 → WorkBuddy 调 CloudBase MCP 执行 → 用 `cloud_gen.py save` 立刻下载归档（返回 URL 约 12 小时有效）→ 人工验图后把 `review` 改 `pass`**。参考图必须放在 `charRefGen` 函数目录内并随代码一起部署，函数从 `__dirname` 读图转 base64。
3. **生模走「透明底拆件图 → 混元 3D → GLB → Blender 组装」**，详见 [混元 3D 图生 3D 与组装](references/cloud_gen.md#图生-3d混元-3d-免费额度)。非标准古建、山石、雕花件不要靠程序化硬雕，原文与实测都证明「直接让 AI 建模一般都很丑，非标准结构还是图生模型更适合」。每件先抠成透明底 PNG（去背景和「AI生成」水印），上传混元 3D「几何生成 / 高模生成」，下载 GLB 归档到 `models_hy3d/`，用 `audit.py` 验模后再按原图尺度摆位。纯几何环境（水面、雾层、天光光束、远山、瀑布、前景岩）仍用程序化网格补齐；需要结构统一的人物先锁整身比例、姿态与关节。
4. **大场景雾气可选 UE5 通道**：UE5 对大场景雾气、体积光、崖壁群楼、远山纵深与水面反射更有优势，已跑通的完整流程见 [UE5 通道与实测要点](references/ue5.md)（含 Blender 环境几何 GLB 桥接、UE 5.9 属性名、体积雾/平面反射配置与后台渲染命令）。未安装或用户未要求时留在 Blender 完成，不擅自下载安装大型软件。控制方式以命令行后台脚本 + MCP 为主，不抢鼠标、不做鼠标模拟演示。
   - **若用户明确要求「跟原图一模一样」且要真 3D 建模**：第一排查项是 **GLB 原厂 PBR 是否被覆写**——严禁把 `BaseColorFactor` 改成纯色、把 `MetallicRoughnessTexture` 换成白图、把 `NormalScale` 压低，否则石门裂纹/楼阁/雕刻会全部消失（详见 [原厂 PBR 铁律](references/ue5.md#原厂-pbr-铁律效果差的头号根因)）。恢复原厂 PBR 后配合雾起点推到主体之后，真 3D 高模即与原图高度一致，侧视/背视均成立。**若用户已给整体一体成型的主题 GLB（自带石门+群楼+双瀑布），直接以其为主体、只补环境与雾光，不要重复程序化建楼阁**；水面反射用「不透明 SSR 静水 + Unlit 正片叠底压暗层」，勿用半透明水面（会被地平线指数雾洗白），详见 [UE5 通道](references/ue5.md#2026-12-26-迭代新主题-glb--ssr-水面--地平雾幕当前最终版-l_shimen)。屏幕投影 UV 只能作逐像素精度校验对照关卡，**不能当真建模交付**。
4. 按 [Blender 制作与检查](references/blender.md) 导入、查看多角度、检查纹理和 UV。记录每件实际修正或退回原因。用 `python <技能目录>/scripts/plan.py check plan.json images` 和 `... meshes` 查缺项。命令检查不代替视觉判断。

## 场景和灯光

按同一份 [Blender 指南](references/blender.md) 先锁机位，白模对齐，再放实体、做材质、打光与合成。保存最早失败图、逐步搭建、真实 Blender 界面、白模、局部材质、分灯和成图。每轮指出画面哪里偏、改了哪个物件或参数、改后差异。没有历史素材时，在副本上补拍并标明复现。

## 演绎和交付

按 [演绎、配乐与交付](references/film.md) 编排。完整交付应有产品或主物独立图、真实三维搭建动作、材质或灯光变化、同机位前后对比、完整成图停留和能听到的音乐。默认用黑底细网格、瑞士国际主义版式、多光标和小尺寸 PNG 标志。使用 Sound 制作新配乐，已有指定音源按用户要求剪辑。默认纯器乐加操作音，无旁白。Windows 下由 `scripts/film_win.py`（Pillow + FFmpeg）替代原 macOS 的 `film.swift` 合成器。

验收要实际打开工程、看关键帧和听最终导出，确认没有丢图、误标或静音。将交付件放在桌面一个扁平文件夹，源素材与可重编脚本收进压缩包。提供本地可打开的链接，说明预演特效、补拍内容、未解决差异及实际生成张数记录。

## 免责与一致性

- 操作轨迹和菜单模拟需标注为「预演」，不能称为多个智能体同时实操的录屏。
- 图片若带模型默认「AI生成」水印，需在验收记录中说明，不得裁掉产品原图字标。
- 清单 `jobs` 中云函数调用按 `state: settled, actual: 0` 记录张数，实际消耗以用户 CloudBase 资源包为准，不沿用历史额度。

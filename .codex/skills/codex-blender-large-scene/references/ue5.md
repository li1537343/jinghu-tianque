# UE5 通道：1:1 正交投影 + 雾气、逆光、崖壁群楼与水面反射

已在 UE 5.9 + GTX 1060 6GB / 16GB RAM / 机械盘实测跑通，工程内含两个关卡：
- **`/Game/ShimenXianque/Maps/L_Shimen`（默认启动，真 3D 主交付）**：混元 3D 原厂 PBR 高模 + Blender 环境几何 + UE5 体积雾/逆光/镜面倒影，侧视/背视均成立，见下文五个重点与「原厂 PBR 铁律」。
- **`/Game/ShimenXianque/Maps/L_Shimen_1to1`（对照参考）**：87 层实体 + 正交相机 + 屏幕投影 UV，正面逐像素对齐（MAE 1.7/255）；仅用于精度校验，换机位纹理会滑动，**不能当「真建模」交付**。见文末「1:1 正交投影通道」。

## 原厂 PBR 铁律（效果差的头号根因）
混元 3D GLB 的 `pbrMetallicRoughness` 原厂为 `baseColorFactor=(1,1,1,1)`、`metallicFactor=1`、`roughnessFactor=1`，
并自带 BaseColor / MetallicRoughness / Normal 三张贴图。石门裂纹、附壁楼阁、雕刻纹样、石柱阴刻**全部在这三张贴图里**。
Interchange 导入后只应关闭虹彩/各向异性并把 `BaseColorFactor=(1,1,1,1)`、`MetallicFactor=1`、`RoughnessFactor=1`、
`NormalScale=1`、`MetallicRoughnessTexture=<folder>_texture_1` 恢复原厂：
- **禁止**把 `BaseColorFactor` 覆写成纯色（会把整座石门洗成素色圆环，细节全丢）；
- **禁止**把 `MetallicRoughnessTexture` / `SpecularTexture` 换成 `/Engine/EngineResources/WhiteSquareTexture`（会抹平粗糙度与金属度变化）；
- **禁止**把 `NormalScale` 压到 0.12（浮雕塌平）。
早期版本「模型效果太差」「与设定图差别太大」的主因就是这些材质覆写，而非建模能力。

## 安装与路径
- 免费政策：线性影像（图片/视频）零版税；游戏收入超 100 万美元才对超出部分收版税。
- 启动器安装目录通过 `GameUserSettings.ini` 的 `DefaultAppInstallLocation` 与 `VaultCacheDirectories` 指定到同一盘（如 `E:\UE5\Engine`、`E:\UE5\VaultCache`）。
- MSI 静默安装若卡在写 `C:\Windows\System32`（无管理员），启动器文件仍会完整解出到 `INSTALLDIR`，把安装目录中的 `msvcp100.dll` 复制到 `Portal/Binaries/Win64/` 即可直接运行。
- 启动报错 `EC-PRM / MF02` 是 `C:\ProgramData\Epic\EpicGamesLauncher\Data\EMS` 文件权限问题：给 Users 完全控制后，关闭启动器、重命名 `EMS\EpicGamesLauncher` 缓存目录让其重建，再带 `-ForcedRestart` 启动。

## 坐标与资产桥接（关键）
- Blender 脚本坐标 `(x,y,z)` → UE：`(x*10, -y*10, z*10)`，统一 `S=10`。
- 4 个混元 3D GLB 直接由 Interchange 导入，坐标与上述约定天然一致；用 `place()` 按包围盒缩放对齐。
- Blender 程序化环境几何（崖壁、远山、松、瀑布、前景岩、水面）单独导出 GLB 给 UE：导出前把所有网格烘焙世界坐标并**整体 ×0.1**，glTF 米→厘米 ×100 后正好等于 `S=10`，UE 里直接放原点、缩放 1 即可严丝合缝。
- 导出脚本参考：`E:/ty/工作/大场景验证/石门仙阙/export_env_ue.py`；UE 构建脚本：`E:/UE5/Projects/ShimenXianque/Scripts/build_ue_scene.py`。

## DefaultEngine.ini 必备项
```ini
r.DynamicGlobalIlluminationMethod=0
r.ReflectionMethod=2
r.SSR.Quality=4
r.SSR.MaxRoughness=0.65
r.SupportGlobalClipPlane=1
r.Fog=1
r.VolumetricFog=1
r.VolumetricFog.GridPixelSize=8
r.VolumetricFog.GridSizeZ=96
r.DefaultFeature.AutoExposure=False
r.AllowStaticLighting=False
r.RayTracing=False
```
`r.SupportGlobalClipPlane=1` 是 `PlanarReflection` 生效的前提。

## UE 5.9 已验证的 Python 属性名
- `ExponentialHeightFogComponent`：`fog_density`、`fog_height_falloff`、`start_distance`、`fog_max_opacity`、`fog_inscattering_luminance`（LinearColor）、`directional_inscattering_luminance`（LinearColor）、`directional_inscattering_exponent`、`directional_inscattering_start_distance`、`enable_volumetric_fog`（**不是** `volumetric_fog`）、`volumetric_fog_scattering_distribution`、`volumetric_fog_albedo`（**Color**，不是 LinearColor）、`volumetric_fog_emissive`（LinearColor）、`volumetric_fog_extinction_scale`、`volumetric_fog_distance`、`second_fog_data`（`ExponentialHeightFogData` 可做贴地第二层雾）。
- `DirectionalLightComponent`：`light_source_angle`（**不是** `source_angle`）、`light_source_soft_angle`、`cast_volumetric_shadow`、`volumetric_scattering_intensity`、`atmosphere_sun_light`、`atmosphere_sun_disk_color_scale`（设 `LinearColor(0,0,0,1)` 隐藏硬太阳盘，只留柔和逆光晕）。
- `SkyAtmosphereComponent`：`rayleigh_scattering_scale`、`mie_scattering_scale`、`mie_anisotropy`、`sky_luminance_factor`（低太阳仰角会把天空染暖，压低 Rayleigh 并设冷蓝 `sky_luminance_factor` 可回到原图冷青雾）。
- `LocalFogVolumeComponent`：`radial_fog_extinction`（默认 1.0，0.0025 几乎不可见；实际用 0.1–0.4）、`height_fog_extinction`、`fog_albedo`、`fog_emissive`。Actor 默认球半径 100 cm，scale 即半径米数。
- `PlanarReflectionComponent`：`screen_percentage`；`normal_distortion_intensity` / `blur_radius` 在 5.9 不存在，用 `prop()` 容错跳过。

## 五个重点的处理（最终实测参数，真 3D 原厂 PBR 版）
1. **雾气层次**：关键是把**雾起点推到石门之后**（`start_distance=3600` cm，石门约在 4420 cm），石门正面只吃 820 cm 雾、雕刻清晰，远景柱与远山吃足雾拉开层次；高度雾 `density=0.0012`、`falloff=0.08`、`max_opacity=0.65`、`fog_inscattering=(0.173,0.264,0.324)`、`directional_inscattering=(1.020,1.224,1.380)`，体积雾 `extinction_scale=0.10`。4 个 `LocalFogVolume` 中石门前方两个 extinction 仅 `0.0035`/`0.0045`（过强会把门体下半部洗白），后方内孔雾团 `0.055`、谷底雾带 `0.030`。天空 `rayleigh=0.002`、`mie=0.040`、`sky_luminance_factor=(1.0,0.98,0.94)` 出冷白逆光，避免低仰角发黄发蓝。逆光太阳 `(0,260,120)` 注视 `(0,0,55)`，`atmosphere_sun_disk_color_scale=0` 隐藏太阳盘，`light_source_angle=6`、`soft_angle=8`、`volumetric_scattering_intensity=2.0`，`cast_volumetric_shadow=True` 必须保持。
2. **崖壁群楼**：石门 GLB 自带环壁雕刻与嵌入楼阁；`Env_MidCliffs` / `Env_Pines` 岩岛已压低高度（z 2–4.5）避免尖刺，移除 `Env_GateCliffs`；石门内缘按原图摆 4 座图生 3D 楼阁 + 小范围暖色 PointLight（`intensity=12`、`attenuation_radius=95`、颜色必须命名参数 `unreal.Color(r=255,g=165,b=95,a=255)`）。暖灯过强（450/420）会把石门打成金色。
3. **远山深度**：三层 `Env_MountainNear/Mid/Far` + 内孔尖峰；山脊面片法线易朝下被背面剔除，`M_Mountain` 必须 `two_sided=True`；配合 3600 cm 雾起点保留灰蓝层叠山影。
4. **瀑布**：带 UV 的丝带网格 + `Panner`/`Sine` 竖向流动半透明材质 + 落点水雾团；宽度 4.6–5.4 Blender 单位，倒影镜像中**排除**瀑布，避免两条白线穿到画面底部。
5. **水面反射**：GTX 1060 上 SSR 在掠射角产生硬白横带、PlanarReflection 不生效，改用稳定的**镜面镜像几何 + 深度渐变半透明水层**（`scripts/make_reflection.py`）：把主体 GLB/崖壁/松树按 `loc.z -> -loc.z`、`scale.z -> -scale.z` 复制一份（不投影，材质沿用原件），水面 `M_WaterGlass` 用 `PixelDepth` 把 opacity 从 0.98 渐变到 0.84，深青底色 (0.005,0.012,0.014) + 微自发光，`rough=0.45 / spec=0.05` 抑制天空镜面泛白。**石门底部贴 z=0 时镜像上缘会露出黑色半圆**，对石门镜像额外 `loc.z -= 180` cm 下沉即可消除。

## 后台运行与渲染（踩坑）
- `-ExecutePythonScript=...` 执行完脚本会立即 `QUIT_EDITOR`，**tick 回调不会跑**，无法渲染。
- 正确方式：`-ExecCmds="py <script.py>" -unattended -nop4 -nosplash -NoSound -d3d12 -Windowed -ResX=1280 -ResY=720 -ModelContextProtocolPort=<非8000端口>`；脚本内用 `register_slate_post_tick_callback` 等着色器稳定后调 `AutomationLibrary.take_high_res_screenshot(...)`，完成后 `unreal.SystemLibrary.quit_editor()`。
- `-RenderOffscreen` 会退化出 Null 设备，不要用于实际渲染。
- 机械盘首次启动 + 材质编译很慢（单进程可能 8–12 分钟），尽量把构建与渲染放在同一进程，迭代时设 `SHIMEN_SKIP_BUILD=1` 跳过重复存盘。
- 重建关卡后首帧材质编译/纹理流送未稳定会在石门表面出现黑色多边形伪影，截图 tick 延到 45 后再拍，或同参数复渲一次即消失。
- tick 回调里不能复用启动时缓存的 `CameraActor` Python 引用，必须按标签重新查找，否则报 `ObjectInstance is null`。

## 1:1 正交投影通道（仅作精度校验对照，不可替代真 3D）
当用户要求「一模一样」时，先核查是不是材质覆写毁掉了原厂 PBR（见「原厂 PBR 铁律」）；通常恢复原厂贴图后真 3D 高模已与设定图高度一致。只有需要逐像素数值校验时才建此对照关卡：

1. **源场景**：`build_scene.py` 生成的 `scene.blend`（正交相机 `ortho_scale=2352`、1 世界单位=1 原图像素、`set_proj_uv()` 按世界 `(x,z)` 写投影 UV，材质为 `ref_full.png` Emission）。它对原图 MAE 1.022/255。
2. **导出**：`export_1to1_ue.py` 打开 `scene.blend`，删相机灯光，逐个 `transform_apply` 烘焙世界坐标、顶点整体 ×0.1，按烘焙后坐标重写 UV，导出 `SourceAssets/env_1to1.glb`（87 个 mesh，glTF 米→厘米 ×100 后恰好等于 Blender 单位 ×10）。UV 的 V 由 Blender 左下原点翻转为 glTF 左上原点，正好对齐原图。
3. **UE 构建**：`build_1to1_ue.py` 导入 `ref_full.png` 为 `T_RefFull`（`srgb=True`、`TC_EDITOR_ICON` 无损、`TMGS_NO_MIPMAPS`、`TA_CLAMP`），建 `M_Proj1to1` Unlit 材质（`shading_model=MSM_UNLIT`、`two_sided=True`、`TextureSample.RGB -> MP_EMISSIVE_COLOR`），87 个网格全放原点、缩放 1，材质统一替换。
4. **相机与后期**：`CameraActor` 设 `projection_mode=ORTHOGRAPHIC`、`ortho_width=23520`（=2352×10）、`aspect_ratio=2352/1008`、位置 UE `(0,40000,0)` 注视原点；`PostProcessVolume` unbound，`auto_exposure_method=AEM_MANUAL`、`auto_exposure_apply_physical_camera_exposure=False`、`tone_curve_amount=0`、`bloom_intensity=0`、`vignette_intensity=0`，杜绝后期色值漂移。
5. **验证**：`render_1to1.py` 出 2352×1008 成图，对 `reference.jpg` MAE 1.725/255（87.61% 像素误差 ≤3），对 `hero_1to1.png` MAE 1.293/255。
6. **已知约束**：投影贴图是正面机位专用，换机位纹理会滑动；需要自由机位/体积雾时切到 `L_Shimen` 关卡。两个关卡共用同一工程与资产目录，互不干扰。

UE 5.9 坑位：`TextureCompressionSettings` **没有** `TC_USER_INTERFACE2D`，要用 `TC_EDITOR_ICON`；`build_1to1_ue.py` 会在贴图已存在时重新套用无损设置，避免复用时漏设。

## 2026-12-26 迭代：新主题 GLB + SSR 水面 + 地平雾幕（当前最终版 `L_Shimen`）
用户提供的 `20261225213048_9ac6cd30.glb`（64MB，1 mesh / 1 PBR 材质 / 3 贴图，包围盒 1.095×0.338×0.970、底面 z=0）**本体已自带完整石门 + 崖壁群楼 + 双瀑布 + 木栈道 + 暖窗**，与设定图逐构件一致。替换旧 Gate 后不要再程序化重复建楼阁/瀑布，只补落点水花、涟漪与环境。摆位：`place(M_THEME, "图生3D_环形青绿石门", (-44,-18,0), (114,114,114), align="bottom")`，并把其材质实例加入原厂 PBR 恢复列表。

五项重点的最终实测方案（覆盖上文早期镜像几何方案）：
1. **雾气层次**：`start_distance=4000 cm`、`density=0.00045`、`falloff=0.045`、`max_opacity=0.50`、体积雾 `extinction_scale=0.12`、逆光 `volumetric_scattering=3.0`；4 个 LocalFogVolume + `Env_HorizonMist` 竖直软雾幕（UV 正弦 × 世界噪声，放在石门之后 y=95）+ `Env_MistSheets` 低空雾片 + `Env_LightShafts` 加色光柱 + `Env_SkyDome` 程序化渐变天空穹（上亮下暗，控制水反射色调）。**LocalFogVolume 的 scale 是半径（×100 cm）**，谷底雾团放 (0,185,6)、Y 半径 12，一旦放到石门附近或 Y 半径过大就会把整座门洗白。
2. **崖壁群楼**：全部来自新主题 GLB；原厂 PBR 恢复后暖窗与红檐自然显现，仅加两盏 9 cd 暖点光，不覆写材质。
3. **远山深度**：`Env_MountainNear/Mid/Far`（240×22 + ridged 噪声）+ `Env_InnerPeak`（-30,175，R=56,H=88），独立 `rock_mat()` 世界噪声 + 分级自发光材质；远景石柱统一赋 `M_PillarFar` 淡青灰岩材质，与前景深色刻纹柱拉开纵深。
4. **瀑布**：主题 GLB 雕刻瀑布 + `Env_Waterfalls` 双层流动水丝叠加（`M_WaterfallFlow` 竖向 Panner + 正弦条纹）+ `Env_FallMist` 水花 + `Env_WaterRipples` 涟漪环。
5. **水面反射（关键突破）**：**放弃半透明水面 + 镜像几何**。半透明水面向下看会穿过指数雾延伸到无限远，被地平线白雾彻底洗白；GTX1060 上也不适合 PlanarReflection。最终方案：不透明静水 `M_WaterSSR`（rough=0.16 / spec=0.72）用 SSR 反射真实门/柱/舟；逆光太阳设 `specular_scale=0.0` 消除正中镜面白光带但保留物体倒影；水面正上方 0.4 cm 加 `Env_WaterTint`，材质 `M_WaterTint` = `BLEND_MODULATE` + `MSM_UNLIT` + `EmissiveColor=(0.20,0.26,0.27)` + opacity 0.95 + 世界 Y 正弦横向波纹，把天空反射压成深青暗水并保留门体倒影。UE 5.9 **没有** `BlendMode.BLEND_MULTIPLY`，正片叠底必须用 `BLEND_MODULATE`；关闭 `图生3D_*` 的 `cast_shadow` 消除水面上柱子的硬斜影条纹。

## 2026-12-26 迭代：《听雪钟谷》混元 3D 单件装配 + 雾谷定镜（`L_BellValley_HY3D`）
视频逐帧解析 → `charRefGen` 批量拆件图（4 张：A01 编钟 / A02 倾倒残钟 / A04 三层楼阁 / A07 红衣人）→ 抠透明底 → 桌面文件夹直传混元 3D 高模生成 → Blender 装配 → UE5.9 定镜。

1. **混元 GLB 导入后的旋转陷阱**：glTF 导入的 mesh 对象默认 `rotation_mode='QUATERNION'`，直接给实例赋 `ob.rotation_euler` **完全无效**（残钟姿态试了 12 个角度画面纹丝不动）。在导入模板上先设 `ob.rotation_mode='XYZ'` 再实例化。每个 200 万面高模用 Decimate ratio≈0.065~0.075 减到 12~15 万面，原厂三张 PBR 贴图与系数不动；4 件成品场景 GLB 90MB / 130 万面，UE 导入与渲染流畅。
2. **原厂 PBR 保护**：UE 侧 `apply_materials()` 的模糊匹配不会命中混元材质名 `Material_0`，原厂 BaseColor / MetallicRoughness / Normal 自动保留，不需要也不允许加入覆写表。
3. **高度雾覆盖中景的关键**：`ExponentialHeightFog` 放 z=200、`fog_height_falloff=0.004`（不是 0.020~0.045）、`fog_density=0.0020`、`start_distance=0`、`fog_max_opacity=0.88`，配 4 个 LocalFogVolume（其中「中景雾幕」放 (0,2400,900)、半径 (2400,800,950)、ext=0.022）才能让 30m 外的楼阁与崖壁真正融进白雾；falloff 过大时雾只贴谷底，中景楼阁依然锐利发黑。
4. **画幅与残钟姿态**：参考视频成片窗近方形，主镜头用 1400×1300、FOV=56；倾倒残钟 A02 本身已是横躺（长轴沿 Y、钟口朝 -Y），在 Blender 里 `rot=(0.25, -0.35, 2.20)` 可得到「钟口朝左下、钟身向右上、厚雪覆背」的参考姿态。
5. **桌面文件夹直传混元 3D**：把透明底 PNG 放到 `桌面/听雪钟谷_混元3D上传`，点击网页「上传图片」后由 Win32 枚举 `#32770` 对话框的 Edit(ctrlID=1148) 写入完整路径 + BM_CLICK 打开(&O, ctrlID=1)；或用文件对话框逐层进入文件夹再选文件，避免剪贴板中文路径粘贴失败。
6. **未消除差异**：环境雪崖/雪石仍为程序化几何（偏简化多边形），雾气浓度与残钟表面亮度低于参考图，900×900 归一化 MAE≈64.6；主体元素（编钟、残钟、楼阁、红衣人、横梁、双瀑布、崖壁）的位置与姿态均已对齐，且全部为真 3D 建模渲染而非投影贴图。

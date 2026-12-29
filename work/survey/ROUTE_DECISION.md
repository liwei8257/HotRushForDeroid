# 技术路线决策：Hot Wheels Infinite Rush（`0400DBB02626E000`）Android 侧

> 2026-12-29 · 目标设备 Lenovo Legion Y900 13"（Snapdragon 8 Elite / Adreno 830 / 16 GB）
> 目标：帧率与画质上限 + 玩法自由度 / mod 能力 + 资源可导出
> 本文为**只读调查**结论，仓库零改动；实测脚本在 `C:\Users\new\AppData\Local\Temp\lead\`。
> 与 `work/survey/ROUTE_NATIVE_PORT.md`（另一会话 17:25 写入）方向一致，但本文**修正其中 4 处数字**并补上 3 项决定性实测，见 §6。

---

## 0. 一句话结论

**不要做原生重写。** "解包资源 + 反编译玩法 → 自建 UE 5.7 Android 客户端"这条路被两个硬事实堵死：

1. **cooked 材质里没有表达式图**（487 个游戏材质 0 命中、1,200 个随机包 0 命中）→ 着色器无法重编译，渲染必须从零重建，画质必然低于现状；
2. **玩法是 5,349 个自研原生类 / 7,975 个原生函数**（Milestone Ignition 框架 40 个模块 + `hotwheels3`），车辆物理自研（`ChaosVehicles` 命中 0）→ 要重写的是"整个游戏"。

**能同时拿到三个目标的路线是：继续跑原版二进制（Swap2-Native），用三个已验证的杠杆——`_P.pak` 配置 overlay（帧率/画质）、资产级 Mod（自由度）、二进制定点 cut（解除限制）——并把已量化的反射符号注入 Ghidra 加速定位。** 帧率上限主要来自"解锁 30 FPS 锁 + 预设纠偏 + 翻译层调优"，而不是换路线。

---

## 1. 本次调查新增 / 修正的事实

### 1.1 决定性实测（本文新做）

| 事实 | 证据 | 影响 |
|---|---|---|
| **cooked 材质无表达式图** | 487 个游戏 `M_`/`BASE_` 材质包中 `MaterialExpression` 命中 **0**；随机 1,200 个游戏包 0 命中；最大材质包 225 KB，内容是 `FMaterialShaderMapContent` / `FShaderUniformBufferParameterInfo` / `FMaterialNumericParameterInfo` 等**预编译着色器映射元数据 + 参数名**；`MF_*` 材质函数包仅 469–502 B（空壳） | 原生 UE 客户端**无法重编译材质** → 渲染从零重建 → 原生路线画质必然低于现状 |
| **蓝图图表仍在** | `WBP_*` 含 `K2Node_DynamicCast_*`，`BP_*` 含 `SimpleConstructionScript`；1,200 个随机包中 31 个含 `K2Node` | 蓝图层可被同版本引擎执行（前提是原生基类存在）——但这救不了渲染 |
| **IoStore 目录索引可解析** | 按 UE5 布局（挂载点 FString → 9,997×16 B 目录项 → 58,769×12 B 文件项 → 56,164 条字符串表）解析，**消费 2,570,418 / 2,570,418 B 完全吻合**；得 46,640 `.uasset` / 11,686 `.ubulk` / 441 `.umap` / 2 `.ushaderbytecode`，所有包 `user_data` → chunk 类型 1 均有效 | 「包 ↔ chunk」映射打通，资产导出/Mod 的前置障碍解除。`ROUTE_NATIVE_PORT.md` 的"tree 格式无法解析"是**用错了结构体**（UE5 是 16 B 目录项 + 12 B 文件项 + 字符串表） |
| **AssetRegistry 正则扫描只是下界** | 名字批次是无分隔符拼接（`HandleUniformScaleHandle/Engine/VREditor/…`）；`/Game/` 出现 189,863 次，正则只得 5,269 个"路径" | `ROUTE_NATIVE_PORT.md` 的 1,215 / 185 / 241 / 5,477 与我早先的同类计数都只能当下界；权威计数需按"长度数组 + blob"解码 |
| **游戏实际是 SM5 桌面渲染器，Nanite / VSM 关闭** | `FeatureLevel=SM5`、`bSupportDesktopRenderer=True`、`r.Nanite.ProjectEnabled=0`、`r.Shadow.Virtual.Enable=0`；Lumen 仅 Docked 软件路径；RVT 开（64 MB 默认池 + 512 MB `PF_DXT5/PF_BC5/PF_DXT5`）；TAAU；CSM 2+2 级联 2048；硬件光追 / Substrate / MegaLights / DBuffer / 静态光照全关 | "Android 没有 SM6/Nanite 会掉画质"的担忧**不成立**；原生路线走 Android Vulkan SM5 桌面渲染器特性集反而对得上——但材质仍无法重编译 |
| **10 个 DLC 全空** | 10 个 addon 包 romfs 均 0 文件 / 0 B；IoStore 只有 `pakchunk0-Switch2` + `global` | 无 DLC 内容要处理；DLC 授权只是占位（可能仍需在二进制里解锁） |
| **音频 = Wwise 事件化打包** | 1,981 个音频 `.uasset` + 78 个 `.ubulk`（如 `Events/Music/Music.ubulk`）；UFS 清单无 `.bnk/.wem` | 音频媒体在资产内；原生路线需 Wwise Android SDK，或从 `.ubulk` 提 `.wem` → 重编码 |
| **纹理是 BC 不是 ASTC** | `bUseASTCTextures=False`；VT 池 `PF_DXT5/PF_BC5/PF_DXT5`；实机 BC7/BC3 | Adreno 原生支持 BC，无需转码（`ROUTE_NATIVE_PORT.md` 的"预计 ASTC"应修正） |

### 1.2 规模（按资产计，非按文件）

| 项 | 数量 |
|---|---|
| UFS 清单 | 112,563 行；`.uasset` 47,275（游戏 45,239 / 引擎 2,036）、`.uexp` 47,716、`.ubulk` 11,955、`.umap` 441 |
| 纹理 `T_` | 12,134 |
| 材质实例 `MI_` | 5,894；材质 `M_` 336 + `BASE_` 151；材质函数 `MF_` 66 |
| 网格 | 静态 `SM_` 3,867；骨骼 `SK_` 610 |
| 蓝图 | `BP_` 545 + `WBP_` 535 = **1,080**（UI 侧约 512；另有引擎/Ignition 侧 18 个 `BP_`） |
| 数据 | 数据资产 `DA_` 2,345；数据表 `DT_` 41；Niagara `NS_` 217；输入动作 `IA_` 238 + `IMC_` 20；关卡序列 `LS_` 45 |
| 玩法数据 | `assets/data/FSM` 2,282 文件（流程状态机）；`Vehicles/Physics/DataAssets` 3,996（车辆调校）；赛道 `OfficialTracks/*.sav` 278 |
| 原生类（反射层静态枚举） | 全部 **10,158** 个 UClass / 215 模块；**游戏 + Ignition 40 模块 5,349**（`hotwheels3` 2,891、`ignitiongameplay` 927、`ignitionrendering` 311、`IgnitionNetwork` 129、`ignitioncore` 121、`ignitionaudio` 108、`IgnitionOnline` 88、`ignitionumg` 69、`ignitionracinggame` 66、`ignitionphysics` 56） |
| 原生函数 / 属性 | 18,972 / 48,636（游戏侧 7,975 / 29,540；`hotwheels3` 3,052 / 14,180） |
| 蓝图 vs C++ | 玩法系统在 C++（类名关键词命中：赛事 948 / UI 947 / 车辆物理 711 / 联网 449 / AI 440）；蓝图是内容层（1,080 个资产） |
| 自研顶点工厂 | 材质着色器映射里出现 `FIgnitionSplineMeshVertexFactoryShaderParameters`、`FIgnitionInstancedSplineCustomDataMeshVertexFactoryShaderParameters` | 原生路线还缺自定义顶点工厂 |

### 1.3 现有方案的开销归属（决定"原生能省多少"）

- **CPU 是原生执行 + HLE**（无 dynarec）：翻译层固有开销只有 NVN 命令重放线程 2.6–3.2 ms/帧 + gate/脏页跟踪；帧时间大头是游戏自己的 UE5 逻辑。
- **GPU 翻译层**：离线 NVN2→SPIR-V（42,914 着色器）+ 运行时重放；修掉 20 ms 着色器黑洞与 pass 拆分后，**剩余翻译固有开销估计 ≤10–15%（约 3–5 ms / 32 ms）**（估算，低置信）。
- **内存**：池 + 镜像双份 DMA-BUF 是翻译层固有成本，已被 Cut #4 + 零拷贝 tbuf 砍掉 1.3–1.4 GiB。

→ **原生路线在帧率上最多再省 3–5 ms，却要重写整个游戏；收益与代价完全不成比例。**

---

## 2. 三条路线的取舍

| 路线 | 能拿到什么 | 代价 / 风险 | 结论 |
|---|---|---|---|
| **A. 维持翻译层 + 榨取**（配置 overlay / 翻译层调优） | 帧率与画质上限的主要来源：解锁 30 FPS 锁、动态分辨率、预设纠偏、着色器库 `-O`、env 开关 | 低；全部可回滚 | **主线（阶段 0）** |
| **B. 资产级 Mod + 二进制定点 cut** | 玩法自由度（车辆调校、赛道、流程、贴图、离线化、DLC 解锁）+ 资源导出 | 中；需包读取/回写器（目录索引已打通）+ 反射符号注入 Ghidra | **主线（阶段 1–3）** |
| **C. 原生 UE 5.7 Android 客户端** | 理论最高自由度 | **致命**：材质无表达式图 → 渲染从零重建；5,349 类 / 7,975 函数 / 29,540 属性 + 自研车辆物理 + 自研顶点工厂 + Wwise + EOS；画质必然低于现状 | **否决**；仅保留"垂直切片"作长期门控 |

---

## 3. 推荐路线（分阶段，每阶段有门禁与验收）

### 阶段 0 — 决策性测量（1–3 天，零代码）

目的：先搞清 Y900 的真实余量，再决定要不要为帧率做任何重投入。

1. **Y900 实测**：按 `AGENT_HANDOFF_Y900.md` 部署，先跑 **stock 掌机档** 5 分钟开放世界；用 `DM_VK_GPUPROF=300`（pass 级；**不要**开 `DM_VK_GPUPROF_DRAWS=1`，会破坏 Adreno GMEM tiling）+ `ctl capture 1` 拆出 present / 屏障 / 上传 / 游戏 draw 四段；记录 SoC 温度与 memory census。
2. **预设纠偏**（已核对 `work/ue5-config/presets/y900-16gb-1080p30.ini`）：
   - 它在 `[Switch2Handheld]` **升到 Docked 档**：`r.VolumetricFog=1`、`r.ShadowQuality=4`、`sg.ViewDistanceQuality=3`、`sg.PostProcessQuality=2`、`sg.EffectsQuality=2`、`sg.FoliageQuality=3`、`r.MaxAnisotropy 4→8`、`r.VT.MaxAnisotropy 8→16`、`r.DepthOfFieldQuality 1→2`、`r.Tonemapper.Quality 2→5` → 在 Adreno 830 上是净增 GPU 负担，**先回退到掌机 stock 档**再逐项 A/B。
   - 它**静默丢掉了 11 个 stock 键**（含 `r.LocalExposure=1`）→ 被丢的键回落引擎默认值；要么显式补回，要么显式置 0 并写注释。`r.LocalExposure` 正是 Adreno 740 上曾烧 20 ms 的那个 CS（boot14/15 已修 shuffle），**修完后值得重新 A/B 打开**。
   - `TextureLODGroups` 有 4 行与 stock 不同（`Character*` `MaxLODSize 4096→2048`、`Shadowmap` `NumStreamedMips -1→3`）；两个 `Switch2Engine` 预设都把 `LowSampleRate 12000→8000` 且无注释 → 逐项确认是否有意。
3. **解锁帧率**：`r.TargetFPS=60` / `rhi.syncinterval=1`（overlay）+ `DM_FPS_TARGET=60`。**风险**：车辆物理是自研固定步长（`ignitionphysics`，无 ChaosVehicles），需确认 >30 FPS 下物理 / 计时 / 动画是否仍正确。**这是最大单项收益，也是最大单项风险。**
4. **翻译层低成本实验**（先 `ctl.txt` 热改）：
   - `spirv-opt -O` 重打标 `dmsh_vk.lib`（翻译器以 `XLATE_DEBUG=1` 产出未优化 SPIR-V，`android/SHADERS.md:259` 称 `-O` 可压到约 40% 体积）→ 可能同时改善 Adreno 编译与执行；需重打标并回归画质。
   - `DM_VK_JOIN=2`（先只统计）→ `=1`；`DM_VK_UB_DEFER=1`；`DM_VK_PUSH_DELTA=1`；`DM_VK_CHUNK=64`；`DM_VK_AFF_REPLAY=<大核掩码>`；`DM_VK_GPU_FLOOR` / `_AUTO`；`DM_VK_OQ_REUSE=2..4`。
   - 线程类：`DM_LOCK_SPIN`、`DM_YIELD_BACKOFF`、`DM_SPIN_POLL`。
   - 已知 no-op（别浪费时间）：`DM_VK_DLSS` / `DM_VK_NDSR`（游戏未调用）、`DM_VK_VRS`（需游戏绑定 shading rate image）。
5. **粗估参考**：S23（Adreno 740）在 8 GB 预设（`r.SetRes=1280x720`、`MinScreenPercentage=75` → 内部约 960×540）开放世界 GPU p50 32 ms。Y900 若按 1080p75%（内部 1440×810，**像素 2.25×**）跑，**未必能稳 30**；先测，必要时用分辨率换帧率（1080p30 高画质 ↔ 720p60）。

**门禁 G0**：若 Y900 回退预设后能稳 1080p30、且 60 FPS 解锁安全 → 帧率目标基本达成，后续资源全部投向自由度（B）。

### 阶段 1 — 资产工具链（1–2 周，同时服务"资源可导出"）

1. **已打通**：目录索引解析器（包 → chunk → 路径）+ `uepak.Toc` + `pyooz`（Oodle）+ pak v12 读取器。
2. **第一个门禁（半天）**：用 CUE4Parse / FModel 直接打开 `pakchunk0-Switch2.utoc/.ucas`（`GAME_UE5_7` = 包版本 522/1017，可能需要 usmap）。**若可用 → 资产浏览/导出几乎免费**；若不可用（5.7.4 紧凑包头未跟进），则自写 UE 5.7 包读取器（紧凑头 + "长度数组 + blob" 名字批次 + 导入/导出表 + 属性标签化）。
3. 备选/补充：`retoc`（Zen ↔ Legacy 转换，需本地 UE 安装里的 `oo2core_9_win64.dll`——你既然要编 UE，装了引擎就有）。
4. **验收**：导出 1 辆整车（`SK_` + 贴图 + 材质参数表）、1 段赛道模块、1 张 `DT_` / `DA_` 数据资产；音频从 `.ubulk` 提 `.wem` → WAV。

### 阶段 2 — 资产级 Mod 闭环（1–2 周，证明"自由度"）

1. 回写器 + 复用 `work/ue5-config/build_overlay_paks.py`（Pak v12 + 空 companion `.utoc/.ucas`，`PakOrder=103` 覆盖 stock）→ `DM_ROMFS_OVERLAY` 挂载。
2. 优先改**数据层**（改动最小、收益最直接）：`assets/data/Vehicles/Physics/DataAssets`（3,996 个调校资产）、`OfficialTracks/*.sav`（278 条赛道）、`assets/data/FSM`（2,282 个流程资产）。
3. **验收**：改一辆车的加速 / 极速实机生效；替换一张 UI 贴图实机生效；用数据或存档解锁全部车辆与赛道（若由数据控制）。

### 阶段 3 — 二进制定点改造（持续，与 1/2 并行）

1. **符号注入**：把反射层产物（10,158 类 / 5,349 游戏类 + 7,975 函数名与地址 + 29,540 属性名与偏移）导入 Ghidra 当 label，并标注 10,167 个 `Z_Construct_UClass_X`、10,158 个 `StaticClass` 槽。**这会把约 19k 个函数（游戏 ~8k）变成有名入口**，是后续所有 cut 的导航基础。（脚本在 `C:\Users\new\AppData\Local\Temp\code-agent\`，产物 `classes.tsv` / `game_classes.tsv`，需先固化进 gitignore 目录。）
2. **目标优先级（按"杠杆"排序，不按体量）**：
   - (a) **实机验证 Cut #5**（20 字节原地补丁，绕过两个离线弹窗；当前 `main.patched.bin` = boot16 `C3F12F44…`，commit `9c057d8` 标注 Popup #2 WIP，**尚未实机验证**）。
   - (b) 30 FPS 锁与固定步长物理的精确位置（阶段 0 若 overlay 解锁不安全，就在这里 cut）。
   - (c) 完整离线模式：238 个 `EOS_*` 导入未解析（宿主拒绝 `EOSSDK-Switch2-Shipping.nro`），14/184 处 `[reg,#0xa00]`（MileNet client 指针）读取疑似无保护 → 需可达性确认后再 patch。
   - (d) DLC 授权 / 内容解锁、调试入口。
3. **机制约束**：只能"原字节断言 + 等长原地替换 + 手工死区 cave"；`main.changed.tsv` 覆盖的 0.32% text 单词宿主会拒绝写入；每次改 cut 要重跑重写器（main 约 7–9 分钟）并逐字节校验。

### 阶段 4 — 原生切片（**门控**，仅在满足条件时启动）

启动条件（任一）：(i) 阶段 0 证明 Y900 在可接受画质下仍达不到目标帧率；或 (ii) 你要的是"可自由改玩法 / 做 mod 的自有工程"，而不是"这个游戏的更好版本"。

若启动，**先做 4–6 周垂直切片**再决定是否继续：

- 用阶段 1 导出的资产（网格 / 贴图 / 参数）在公开 UE 5.7 源码工程里**重建材质**（没有表达式图，这是必须做的）；
- 自写一套车辆物理（对照 `ignitionphysics` 的 56 类 / 1,550 属性与调校数据资产）；
- 跑通"1 辆车 + 1 段赛道"，与翻译层版本对比画质 / 帧率；
- **止损条件**：画质明显低于翻译层版本，或工作量超出预期 → 停止，资源全部投入 A / B。

---

## 4. 风险与对策

| 风险 | 说明 | 对策 |
|---|---|---|
| 60 FPS 解锁破坏物理 / 计时 | 车辆物理是自研固定步长 | 先 overlay 试 + 固定赛道对比圈速 / 碰撞；必要时走阶段 3 定点 cut |
| Y900 1080p 跑不满 30 | 预设升到 Docked 档 + 像素 2.25× | 阶段 0 先回退预设；用 DynamicRes 与分辨率换帧率 |
| `spirv-opt -O` 改变画质 / 稳定性 | 需重打标 `dmsh_vk.lib` | 可回滚（保留旧 lib），逐批验证 |
| 仓库正被另一会话修改 | HEAD `644f93d`，22 个未跟踪文件，`patches.py` 正在做 Cut #5b | 动 `patches.py` / `main.patched.bin` 前先对账；本文不覆盖 `ROUTE_NATIVE_PORT.md` |
| CUE4Parse 读不了 5.7.4 | 紧凑包头可能未跟进 | 阶段 1 门禁；备选自写读取器 |
| 离线化残余崩溃 | 238 个 EOS 导入 + 14 处疑似无保护指针 | 沿已审计路径（FSM Error 出口 + Cancel 转移）；做可达性确认 |
| 反射计数口径 | 5,349 含 `ignitiongametests` / `ignitiontools` / `ignitionmaterialseditor` 等非玩法残留；bitfield 偏移编码不同；±5% | 用可达性分析（从资产引用出发）收敛到真正需要重实现的子集 |

---

## 5. 工具与缺口

| 需要 | 现状 |
|---|---|
| 目录索引 / pak v12 / IoStore TOC / Oodle | **已有**（`uepak.Toc`、`nup.py`、`pyooz`、本文的目录索引解析器） |
| UE 5.7 包读取 / 回写 | 缺；先试 CUE4Parse / FModel（`GAME_UE5_7`），不行再自写 |
| Ghidra / IDA | 未装；反射符号表已产出（在 temp），需固化 |
| UE 5.7 源码 + Android 工具链 | 你有 Epic 账号 + 编译机；**仅阶段 4 需要** |
| Wwise 音频导出 | 需 `wwiser` / `vgmstream` 之类，从 `.ubulk` 提 `.wem` |
| `oo2core_9_win64.dll` | 装 UE 后即有（`retoc` 需要） |

---

## 6. 与另一份文档的关系

`work/survey/ROUTE_NATIVE_PORT.md`（另一会话 17:25 写入，HEAD 已到 `644f93d`）的路线方向（overlay 解锁帧率 → 资产 Mod → Ghidra → 原生切片门控）与本文一致。本文**修正**其中 4 处：

1. 蓝图 241 → **1,080 个资产**（清单按 `.uasset` 计；AssetRegistry 正则扫描是拼接损坏后的下界）；
2. "IoStore 目录索引无法解析" → **可解析**（用错结构体；UE5 是 16 B 目录项 + 12 B 文件项 + 字符串表）;
3. "纹理预计 ASTC" → **BC**（`bUseASTCTextures=False` + VT 池 `PF_DXT5/PF_BC5`）;
4. "FModel / umodel 都读不了 5.7" → **待实测**（CUE4Parse 有 `GAME_UE5_7` = 522/1017；老工具确实读不了紧凑包头）。

并**新增**三项决定性实测：材质无表达式图、蓝图图表仍在、游戏实际是 SM5 桌面渲染器（Nanite / VSM 关）。

---

## 7. 法律边界

与仓库现有声明一致：只分析自己合法持有的 `.nup`；不提交任何游戏资源、解包产物、着色器库、密钥；解包 / 导出产物只放 gitignore 目录；原生路线即使成功也仅自用、不分发。

---

## 8. 附注：`Swap2-Native 0.2.7-beta` 实测环境变量核验（2026-12-29）

直接对照 `downloads/swap2-native-0.2.7-beta.apk` 内 `libnxhost.so` 与 `Swap2-Native/dm/gfx/vk_android/` 核验：

- **确认存在（可立即用于 Stage-0 A/B 实验）**：`DM_VK_UB_DEFER`（`vka_exec.c:2072`，默认 `0`）、`DM_VK_PUSH_DELTA`（`vka_draw.c:1472`，默认 `0`）、`DM_VK_OQ_REUSE`（`vka_oqflush.h:23`）、`DM_VK_AFF_REPLAY`（`vka_worker.c:58`，十进制 CPU 位掩码；S23 `policy0=0..2 @ 2.02 GHz`, `policy3=3..6 @ 2.80 GHz`, `policy7=7 @ 3.36 GHz`，故 `192` = CPUs 6–7）、`DM_VK_CHUNK` / `DM_VK_CHUNK_PASS`（`vka_exec.c:1285`，默认 `200`）、`DM_VK_GPU_FLOOR`（`vka_dev.c:1487`）、`DM_VK_ADPF_SPAN_ANY`、`DM_YIELD_BACKOFF`、`DM_SPIN_POLL`、`DM_FPS_TARGET`。
- **`0.2.7-beta` 中不存在（勿浪费时间配置）**：`DM_VK_JOIN`、`DM_LOCK_SPIN`。
- **着色器离线优化工具链状态**：`tools/SPIRV-Tools-opt.dll` 已存在，但主机当前未安装 `spirv-opt.exe`。
- **已落地的可选 60 FPS 预设档位**（完全保留既有 30 FPS 档位不动）：
  - `work/ue5-config/presets/y900-16gb-1080p60.ini` + `Switch2Engine-y900-60fps-no-eos.ini`（回归干净的 Switch 2 Handheld 原生 scalability，补齐遗漏的 11 个 Handheld 键含 `r.LocalExposure=1`，`1080p` 输出、`66.67%` 基准、DynamicRes `50–85%`、`r.TargetFPS=60`、`rhi.syncinterval=1`）。
  - `work/ue5-config/presets/8gen2-8gb-60fps-test.ini` + `Switch2Engine-8gen2-8gb-60fps-no-eos.ini`（基于已防 OOM 的 `8gen2-8gb-bringup.ini`，仅解锁 `60 FPS` 与 `50–100%` DynamicRes 用于 S23 物理安全性与 CPU/GPU 基线验证）。

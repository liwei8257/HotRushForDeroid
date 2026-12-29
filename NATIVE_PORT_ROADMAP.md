# 原生移植技术路线 — Hot Wheels Infinite Rush (`0400DBB02626E000`)

> **目标**：绕开 Swap2-Native 翻译层（HLE + NVN2→Vulkan 着色器翻译），走**逆向工程 / 原生重建**路线，
> 在 Android 上获得**更高帧率、更低内存、更高自由度**（模组、自定义赛道、60 FPS、离线无 EOS）。
> 本文基于对本工程与游戏本体的实际调查（非推测），给出可落地的分阶段技术路线。
>
> **调查日期**：2026-12-29 · **配套现状**：翻译层路线已达 `boot15`（8 GB S23 开放世界 28.8–29.1 FPS）。
> **法律边界**：与现有仓库一致 —— 仅个人互操作/研究用途，**不 redistribution 任何版权资源**；
> 所有解包产物落在 gitignored 目录，绝不入库。

---

## 0. 调查结论速览（TL;DR）

| 维度 | 实测事实 | 对原生路线的意义 |
|---|---|---|
| **游戏本体** | `C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup`，15,984,378,262 B（≈14.9 GiB），已确认存在 | 资源源头就绪 |
| **加密** | Pak v12 与 IoStore v8 **全部未加密**（`encrypted_index=0`，`PakSigningRequired=False`） | **无需找密钥**，解包零门槛 |
| **压缩** | Oodle Mermaid（`8C 0A`），`.venv` 已装 `pyooz 0.0.8`，实测 **2,799/2,799 着色器组 + ExportBundleData/BulkData chunk 全部解码成功** | 解压器现成且已验证 |
| **引擎** | UE **5.7.4**，项目 `hotwheels3`，Milestone CL `1909827`，Shipping（`Distribution=1`） | 需匹配 5.7 的资源解析（前沿版本，外部工具可能滞后） |
| **资源规模** | UFS manifest **112,563** 文件：`.uasset` 47,275 / `.uexp` 47,716 / `.ubulk` 11,955 / `.umap` **441 张地图** / `.res` 3,438；`hotwheels3/Content/assets` 占 101,737 | 完整 3A 级体量，重建工作量大 |
| **玩法架构** | AssetRegistry 显示玩法主要是**原生 C++**：`hotwheels3` 模块（`CollectibleActor` 1,568 / `TrafficLightControllerActor` 444 / `WaypointMarkerGroupActor` 312 / `ActivityPortal` 243 / `StartingGridModule` 216 / `TrackEditor` 137 / `WayPointActor` 86 …）+ Milestone **`ignition` 插件套件**（`ignitiongameplay.IgnitionSplineActor` 9,580、`ignitionracingai`、`ignitionracinggame`、`ignitionphysics`、`ignitionwater`、`ignitionaudio`）；`BlueprintGeneratedClass` 引用仅 48 | **反编译玩法 = 逆向 main NSO 的 C++**，蓝图占比小；类名地图已现成 |
| **图形** | NVN2 RHI，`SF_GLSL_SWITCH2`，**50,363 着色器**；`bUseASTCTextures=False` → 纹理为 **BC 格式**（BC7/BC5/BC1，BulkData 实测 `0xFF…` BC7 块） | 纹理需 BC→ASTC/ETC2 转换；**现有 NVN2→SPIR-V 翻译器可复用** |
| **音频** | **Wwise**（`.res`/`.bnk`/`.wem`，`ignitionaudiowwise`） | 需 vgmstream 转码或接 Wwise SDK |
| **在线** | `OnlineSubsystemMilestoneEOS` + `EOSSDK-Switch2-Shipping.nro`（离线按 Start 会空指针崩溃） | 原生重建可**彻底甩掉 EOS**，离线自由度大增 |
| **已有 RE 方法学** | `work/survey/` 41 个未提交脚本已用 capstone 反汇编 `main.patched.bin` 的登录/MileNet FSM、弹窗状态机 | 二进制逆向管线**已跑通**，可直接扩展到玩法类 |

**一句话判断**：解包与资源转换**完全可行且已验证**；真正的硬骨头是**玩法 C++ 逆向**与**材质/着色器平台迁移**。
推荐走**「资源提取 + 原生 UE5 重建垂直切片」**的渐进路线（下文路线 D），而非一次性二进制重编译。

---

## 1. 现状路线的天花板（为什么要换路线）

翻译层路线（`HANDOFF.md` boot1→boot15）已把 8 GB S23 推到开放世界 **28.8–29.1 FPS / GPU p50 32.1 ms / SoC 64.5°C / 0 OOM**。
但它的结构性开销无法根除：

1. **CPU HLE 开销**：Horizon SVC / nn SDK 服务由宿主模拟，每次调用都是翻译层陷阱。
2. **NVN2→Vulkan 着色器翻译**：50,363 个着色器离线翻译 + 运行时管线编译；`boot14` 单个 Bilateral Grid CS 曾烧 20 ms/帧，靠 SSA 提升才解决——这类「翻译器漏匹配」会持续出现。
3. **内存双缓冲**：BC 纹理走 DMA-BUF placed pool + VkImage 两份（boot6 的 2× 乘数），即便 Cut #4 + 零拷贝 texel buffer 优化后仍 ~1 GB RSS。
4. **自由度受限**：玩法逻辑锁在二进制里，只能打补丁（cut/cave），无法真正修改玩法、加模组、改赛道、解锁 60 FPS。

原生路线直接消灭 1/2/3，并打开 4。

---

## 2. 候选路线对比

### 路线 A — 纯资源提取 + 玩法完全重写（「OpenMW 式」）
提取全部资源 → 在原生引擎里**从零重写玩法**。
- ✅ 自由度最高、性能上限最高、可彻底离线。
- ❌ 工作量最大：赛车物理、AI、收集品、进度、UI 全部要重写；忠实还原需数年。
- 适用：作为**长期愿景**，不作为起步。

### 路线 B — 静态二进制重编译（把 main NSO 重编译为 Android ELF）
游戏本就是 AArch64，Android 也是 ARM64，理论上可静态翻译/重编译并替换 NVN2/nn SDK。
- ❌ ** effort/reward 最差**：122 MiB  stripped UE5+ignition C++，NVN2RHI 与 Switch2 平台层已编译进二进制，无源码情况下把 NVN2RHI 换成 Vulkan RHI 近乎不可能。
- 结论：**不推荐**作为主路线（本质上就是 Swap2-Native 在做的事，离线做不会更简单）。

### 路线 C — Cooked 资源运行时重建（原生 UE5.7 壳直接加载 cooked IoStore）
做一个原生 Android UE5.7 Shipping 壳，运行时挂载游戏 cooked IoStore，重建 `hotwheels3`+`ignition` 原生类注册使 cooked 资源可解析。
- ✅ 保真度最高（直接用原地图/网格/动画/蓝图字节码）。
- ❌ 需精确重建原生类的属性布局与序列化（海量 RE）；**cooked 材质是 `SF_GLSL_SWITCH2` 平台着色器**，Android 需 `SF_VULKAN_*`，而 cooked 材质无图可重 cook。
- 结论：**高保真终局形态**，但门槛极高，作为路线 D 成熟后的演进方向。

### 路线 D — 资源提取 + 原生 UE5 重建垂直切片（**推荐**）
渐进式：先解包+转换资源 → 逆向核心玩法 → 原生 UE5.7 Android 工程重导入资源、重建材质、原生重实现玩法 → 先做出**可驾驶垂直切片**（一条赛道 + 一辆车 + 收集品 + HUD），再扩展。
- ✅ 风险可控、每阶段有可玩产出、性能/自由度收益即时可见。
- ✅ 最大化复用本工程已有资产（解包器、NVN2→SPIR-V 翻译器、RE 方法学、配置预设）。
- ⚠️ 材质需重建（或用翻译器交叉编译 cooked 着色器，见 §4.4）。
- 结论：**主路线**。下文 §3–§6 全部围绕它展开。

---

## 3. 推荐路线 D 的分阶段计划

### Phase 0 — 解包基础设施（1–2 周）
**目标**：把 `.nup` 里的资源完整、可复现地导出到 gitignored 工作目录。

1. **IoStore v8 提取器**（核心工具任务）：
   - 现有 `uepak.Toc` 已能读 v8 头部/chunk 表/压缩块（实测 61,569 chunk 全解析）。
   - **待补**：目录索引是 UE5 树形结构 `FIoDirectoryIndexEntry`/`FIoFileIndexEntry`（`Name + FirstChildDirectoryIndex + NextSiblingDirectoryIndex + FirstFileIndex`，`0xFFFFFFFF` 哨兵），本次 flat 解析在 `0x700` 处失败已定位原因。需按树形遍历重建 `目录→文件→chunk` 映射。
   - **ExportBundleData → .uasset/.uexp 重建**：chunk type 1（47,081 个）是 cooked export bundle，需结合 ContainerHeader（type 6）+ ScriptObjects（`global.ucas`）重建包头/导出表。建议**优先评估 CUE4Parse**（开源 UE 资源库，支持 IoStore）能否吃下 UE5.7 的 v8/+1 偏移 chunk 类型；若滞后则基于 `uepak.py` 自研。
   - 实测可行性：type 1 chunk 解码出 `Blueprint`/`World` 类名；type 2 BulkData 解码出 BC7 纹理块与索引缓冲。**数据可达已证实**。
2. **Pak v12 提取器**：`route_survey_assets.py` 的 `Pak12` 类已能读 v12 全目录索引（5,173 条），直接复用导出 config/字体/本地化/AssetRegistry。
3. **产物**：`work/route-native/extracted/`（gitignored）下按原路径还原 `.uasset/.uexp/.ubulk/.umap` + loose 文件；输出 `asset_index.tsv`（路径→类→大小）。

**决策门 G0**：能完整导出 ≥1 张地图 + 其依赖网格/纹理，且 CUE4Parse 或自研解析器可读取导出包。否则停在工具层攻关。

### Phase 1 — 资源转换管线（2–4 周）
**目标**：把 cooked 资源转成原生引擎可导入的格式。

| 资源 | 源格式 | 目标格式 | 工具 |
|---|---|---|---|
| 静态/骨骼网格 | UE5 cooked StaticMesh/SkeletalMesh | **glTF 2.0 / FBX** | CUE4Parse 导出 / UE 序列化反解 |
| 纹理 | **BC7/BC5/BC1**（`bUseASTCTextures=False`） | PNG（中间）→ **ASTC 4x4/6x6 / ETC2**（Adreno 原生） | BC 解码（`bcdec`/DirectXTex）+ `astcenc`/`etcpak` |
| 动画 | AnimSequence（ACL 压缩，`ACLPlugin`） | glTF 动画 / UE AnimSequence | ACL 解压 + 重定向 |
| 地图 | `.umap`（441 张，cooked actor 列表） | 原生关卡（actor 变换 + 资源引用） | 解析 World/Level 导出，导出 actor 清单 |
| 音频 | Wwise `.wem/.bnk/.res` | WAV/OGG（中间）→ 原生音频 | **vgmstream** |
| UI | Slate `.png/.svg/.ufont/.locres` | 原生 UMG/字体 | 直接复用 + 本地化解包 |
| 材质 | cooked Material/MIC（**无图**） | 原生材质 | 见 §4.4（重建 or 着色器交叉编译） |

**决策门 G1**：一条赛道的网格+纹理+动画能在原生 UE5.7 Android 工程里正确显示（静态展示即可）。

### Phase 2 — 玩法逆向（与 Phase 1 并行，持续）
**目标**：从 main NSO 重建核心玩法逻辑的「规格说明」，指导原生重实现。

1. **类地图驱动**：AssetRegistry 已给出原生类清单（§0）。以 `hotwheels3` 模块类为锚点：
   - 赛道/进度：`TrackEditor`、`WayPointActor`、`WaypointMarkerGroupActor`、`StartingGridModule`、`ignitiongameplay.IgnitionSplineActor`（样条赛道）。
   - 玩法对象：`CollectibleActor`、`CollectibleStickerActor`、`ActivityPortal`、`EventPortal`、`TrafficLightControllerActor`。
   - 赛车/AI/物理：`ignitionracinggame`、`ignitionracingai`、`ignitionphysics`。
2. **反汇编管线**：复用 `work/survey/` 已跑通的方法（capstone + UTF-16/ASCII 字符串锚点 + vtable 定位 + FSM 状态追踪），
   用 `nso2elf.py`/`nso_fnmap.py`/`nso_syms.py` 把 main NSO 转 ELF 导入 **Ghidra/IDA**，按类名/字符串交叉引用定位函数。
3. **优先逆向**：车辆物理参数（加速/转向/漂移）、收集品判定、赛道样条跟随、计时/排名、进度存档结构。
4. **产物**：`work/route-native/re/<class>.md` 玩法规格 + 关键常量表。

**决策门 G2**：能写出「一辆车沿样条赛道行驶 + 吃收集品 + 计时」的完整逻辑规格。

### Phase 3 — 原生 UE5.7 Android 垂直切片（4–8 周）
**目标**：可玩的最小闭环。

1. 建原生 **UE5.7 Android** 工程（Vulkan、`SF_VULKAN_ES31`/`SM5`、ASTC、移动渲染器），复用 `work/ue5-config/presets/` 的调优经验。
2. 重导入 Phase 1 转换的赛道/车辆/纹理/动画；重建材质（§4.4）。
3. 按 Phase 2 规格**原生重实现**玩法类（C++ 或蓝图）：车辆控制、收集品、HUD、计时。
4. 接 Wwise（或转码后的原生音频）；**完全离线，无 EOS**。
5. 实机验证：S23 / Y900，目标 **1080p 60 FPS 或 1440p 30 FPS**，RSS 显著低于翻译层。

**决策门 G3**：垂直切片在目标设备稳定可玩，帧率/内存优于翻译层 boot15。

### Phase 4 — 扩展与演进（长期）
- 逐步覆盖更多赛道/车辆/模式；模组工具（自定义赛道导入）。
- 视保真度需求向**路线 C**演进：重建原生类序列化，直接加载 cooked 资源，减少重实现偏差。
- 复用 NVN2→SPIR-V 翻译器做 cooked 材质着色器交叉编译，逼近原版画质。

---

## 4. 关键技术难点与对策

### 4.1 UE 5.7.4 前沿版本 → 外部工具滞后
CUE4Parse/FModel 对 IoStore v8、Pak v12、+1 偏移 chunk 类型（本游戏 type 1=ExportBundleData、8=ShaderLibrary、9=ShaderCode）的支持可能不全。
**对策**：本工程 `uepak.py` 已验证可读 v8 TOC + v12 Pak + Oodle 解码，作为兜底自研基座；优先尝试 CUE4Parse，缺口处用 `uepak.py` 补。

### 4.2 玩法是原生 C++（不是蓝图）→ 逆向成本高
AssetRegistry 证实玩法在 `hotwheels3`+`ignition` 原生模块，蓝图极少。
**对策**：不追求逐指令还原，而是**逆向出规格 + 常量**，原生重实现（路线 D）。类名/字符串/vtable 地图已现成，RE 管线已跑通。

### 4.3 纹理 BC → Android
Adreno 不原生吃 BC7；BC 纹理也是翻译层内存双缓冲的根源。
**对策**：BC 解码 → ASTC（Adreno 原生，体积约为 BC7 的一半）/ETC2。这是**原生路线内存收益的最大来源**。

### 4.4 材质无 cooked 图 → 两条子路
- **D-1 重建材质**：用提取的纹理贴图（BaseColor/Normal/Roughness/Metallic）在原生引擎重建 PBR 材质。工作量中等，画质接近。
- **D-2 着色器交叉编译**：复用本工程 **NVN2→SPIR-V 翻译器**（42,914 着色器已验证）把 cooked 材质着色器转成 Vulkan SPIR-V，配原生材质绑定。保真度更高，但需处理平台 ABI 差异（`boot9`/`boot13` 的 FETCH1D/UINT 修复经验可复用）。
- **建议**：垂直切片用 D-1 快速见效；追求原版画质时切 D-2。

### 4.5 Wwise 音频
**对策**：vgmstream 转码为原生音频起步；若要原版混音/互动音乐，接 Wwise SDK（需授权）。

### 4.6 法律
仅个人互操作/研究；解包产物全部 gitignored，**不入库、不分发**；沿用仓库现有 Legal Notice。

---

## 5. 预期收益（相对翻译层 boot15）

| 指标 | 翻译层 boot15（8 GB S23） | 原生路线预期 | 来源 |
|---|---|---|---|
| 开放世界帧率 | 28.8–29.1 FPS（GPU p50 32 ms） | **1080p 60 FPS 可期**（8 Elite）/ 8 Gen 2 稳 30+ | 去掉 HLE + 着色器翻译开销 |
| 内存 | RSS ~1,038 MB，BC 双缓冲 | **显著下降**（ASTC ≈ BC7 ½ 体积，无 DMA-BUF 双份） | §4.3 |
| 温度 | SoC 64.5°C | 更低（无翻译层 CPU 陷阱 + 移动渲染器） | 原生 Vulkan |
| 自由度 | 仅二进制补丁 | **模组/自定义赛道/60 FPS/彻底离线** | 玩法源码级重建 |
| 在线依赖 | EOS（离线崩溃需补丁） | **无 EOS** | 原生重建 |

> 注：收益为方向性预估，需 Phase 3 实机验证；垂直切片阶段即可量化对比。

---

## 6. 立即可执行的下一步（无需等待决策）

1. **补全 IoStore 树形目录索引解析**（`work/survey/route_asset_census.py` 已定位失败点），产出 `iostore_files.tsv` 全量包清单。
2. **评估 CUE4Parse 对 UE5.7 的支持**：拉取源码，尝试加载本游戏 IoStore；记录缺口。
3. **导出一个完整地图依赖闭包**（选 `hotwheels3/Content/maps` 下一张赛道）作为 Phase 0/1 的试金石。
4. **扩展 RE 管线到玩法类**：用 `nso2elf.py` 转 ELF，Ghidra 定位 `CollectibleActor`/`IgnitionSplineActor` 关键函数。
5. 把本次普查脚本与产物纳入 `work/route-native/`（gitignored），与翻译层工作区隔离。

---

## 附：本次调查产出（均在 gitignored `work/survey/route_survey_out/`）
- `Manifest_UFSFiles_Switch2.txt`（112,563 文件全清单，已提取）
- `pak/hotwheels3/AssetRegistry.bin`（68.7 MB，类地图来源）
- `pak/hotwheels3/hotwheels3.uproject` + 207 个 `.uplugin`（插件架构）
- `route_asset_census.py`（可复现普查脚本：IoStore chunk 统计 + manifest + AssetRegistry 类引用）
- 可行性证据：ExportBundleData/BulkData chunk 经 `pyooz` 解码成功，识别出 BC7 纹理块、索引缓冲、`Blueprint`/`World` 类名。
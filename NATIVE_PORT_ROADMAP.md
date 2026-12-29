# 原生移植技术路线 — Hot Wheels Infinite Rush (`0400DBB02626E000`)

> **目标**：绕开 Swap2-Native 翻译层（HLE + NVN2→Vulkan 着色器翻译），走**逆向工程 / 原生重建**路线，
> 在 Android 上以**更高自由度**（模组、自定义赛道、离线无 EOS）为确定方向，并通过实机阶段门验证能否获得**更高帧率、更低内存**；60 FPS 仅作为性能档探索目标。
> 本文基于对本工程与游戏本体的实际调查，给出可落地的分阶段技术路线；**实测事实、目录证据和待验证推断分开标注**，性能收益必须通过阶段门验证。
>
> **调查日期**：2026-12-29 · **配套现状**：翻译层路线已达 `boot15`（8 GB S23 开放世界 28.8–29.1 FPS）。
> **法律边界**：与现有仓库一致 —— 仅个人互操作/研究用途，**不再分发任何版权资源**；
> 所有解包产物落在 gitignored 目录，绝不入库。

---

## 0. 调查结论速览（TL;DR）

| 维度 | 实测事实 | 对原生路线的意义 |
|---|---|---|
| **游戏本体** | `C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup`，15,984,378,262 B（≈14.9 GiB），已确认存在 | 资源源头就绪 |
| **加密** | Pak v12 与 IoStore v8 **全部未加密**（`encrypted_index=0`，`PakSigningRequired=False`） | **无需找密钥**，容器读取门槛显著降低，但不等于对象语义已恢复 |
| **压缩** | Oodle Mermaid（`8C 0A`），`.venv` 已装 `pyooz 0.0.8`，实测 **2,799/2,799 着色器组 + 代表性 ExportBundleData/BulkData 样本解码成功** | 底层解压器现成；尚不能外推为所有对象语义解析成功 |
| **引擎** | UE **5.7.4**，项目 `hotwheels3`，Milestone CL `1909827`，Shipping（`Distribution=1`） | 需匹配 5.7 的资源解析（前沿版本，外部工具可能滞后） |
| **资源规模** | UFS manifest **112,563** 文件：`.uasset` 47,275 / `.uexp` 47,716 / `.ubulk` 11,955 / `.umap` **441 张地图** / `.res` 3,438；`hotwheels3/Content/assets` 占 101,737 | 完整 3A 级体量，重建工作量大 |
| **AssetRegistry** | v22 已实际解析出 **52,526 条资产记录**：Texture2D 18,676 / MaterialInstanceConstant 6,206 / StaticMesh 4,124 / SkeletalMesh 857 / World 441 / PhysicsAsset 278 / AkAudioEvent 895；另有 **Blueprint 3,157 + 生成类 3,215**、**WidgetBlueprint 1,165 + 生成类 1,165** | 类型和资源闭包可以数据化；**不能据此声称图、字节码或 C++ 已恢复**，更不能说蓝图占比很小 |
| **数据驱动玩法** | Pak 内 `hotwheels3/Content/assets/data/db/NoCook/db.sqlite3`（1,654,784 B）已只读解析出 **77 张表**：Vehicles 268（按原查询过滤后 244）/ CareerEvents 513（过滤后 500）/ CareerActivities 134 / UnleashedMissions 330 / TrackList 210（过滤后 71）；`Queries.xml` 给出实际过滤条件 | **先恢复数据和规则，再反编译缺失算法**；SQLite 是静态内容 DB，不是玩家存档，展示星级/统计数据也不能直接当物理模型 |
| **玩法架构** | AssetRegistry/反射可见 `hotwheels3` 原生类（`CollectibleActor`、`TrafficLightControllerActor`、`WaypointMarkerGroupActor`、`ActivityPortal`、`StartingGridModule`、`TrackEditor` 等）+ Milestone **`ignition` 插件套件**（`ignitiongameplay`、`ignitionracingai`、`ignitionracinggame`、`ignitionphysics` 等）；同时配置明确引用 `RaceGameMode`、`TrackEditorBP`、`GameInstance_BP` 等蓝图 | **原生 C++ 框架 + 数据表 + 蓝图混合**；不能用 AssetRegistry 的 `BlueprintGeneratedClass` 引用数推断蓝图占比。Ignition 车辆物理/AI 需要定向逆向 |
| **图形** | NVN2 RHI，`SF_GLSL_SWITCH2`，50,363 条着色器记录 / 42,919 个唯一着色器；`bUseASTCTextures=False` | 纹理需按实际格式做 BC→ASTC/ETC2 转换；现有 SPIR-V 仅作为**自研 Vulkan 渲染或材质语义的参考**，不能直接变成 UE Android 材质图 |
| **音频** | **Wwise**（AkAudioEvent 895、`ignitionaudiowwise`；代表性 `.ubulk` 已触达 `BKHD` 银行封装） | 媒体 codec/播放尚待验证；事件、RTPC、3D 定位和音乐转场仍需重建，或评估匹配版本/授权的 Wwise SDK |
| **在线** | `OnlineSubsystemMilestoneEOS` + `EOSSDK-Switch2-Shipping.nro`（离线按 Start 会空指针崩溃） | 原生重建可**彻底甩掉 EOS**，离线自由度大增 |
| **已有 RE 方法学** | `work/survey/` 已有多组未提交 capstone 脚本分析 `main.patched.bin` 的登录/MileNet FSM、弹窗状态机 | 字符串/xref/vtable 方法可复用到玩法类；原始 NSO 与 patched 布局仍需分开 |

**一句话判断**：容器读取、Oodle 解压、包路径恢复和部分数据/负载样本解析已验证；**完整语义解析与跨平台资源转换尚待样本验收**。真正的硬骨头是 Ignition 车辆物理/AI、地图依赖闭包和材质/着色器平台迁移。
推荐走**「资源提取 + 原生 UE5 重建垂直切片」**的渐进路线（下文路线 D），而非一次性二进制重编译。

---

## 1. 现状基线与换路线动机

翻译层路线（`HANDOFF.md` boot1→boot15）已把 8 GB S23 推到开放世界 **28.8–29.1 FPS / GPU p50 32.1 ms / SoC 64.5°C，并在已测 120+ 秒窗口内 0 OOM**。但原始 `work/device/boot15.log` 还显示：稳定段 GPU p50 为 **32.08–32.20 ms**，Vulkan replay `recording` 同时为 **25.44–26.72 ms**（较早窗口为 32.88 ms）；二者可能流水重叠，**不能相加**，但都已接近 30 Hz 预算。
它仍存在以下结构性成本与修改边界：

1. **CPU HLE 与命令提交开销**：Horizon SVC / nn SDK 服务由宿主回答，NVN 调用还需转成 Vulkan replay；boot15 每帧约 2,464–2,478 draws / 71 render passes，录制本身已接近帧预算。
2. **着色器与管线迁移成本**：着色器主要已离线翻译（并非每帧重新翻译），但运行时仍有 Vulkan 命令重放、PSO 编译/缓存和驱动优化问题；`boot14` 单个 Bilateral Grid CS 曾烧 20 ms/帧，靠 SSA 提升才解决。
3. **完整内存账本压力**：boot15 稳定段 RSS 约 0.9–1.1 GiB，同时 swap PSS 约 2.4–2.6 GiB，renderer accounting 另有 pools/images/staging；不能只拿 RSS 判断内存问题已经消失。Cut #4 已修复特定池双份问题，不能继续把旧 boot6 的 2× 乘数当作当前未修复事实。
4. **自由度受限**：玩法逻辑锁在二进制里，只能打补丁（cut/cave），无法真正修改玩法、加模组、改赛道、解锁 60 FPS。

完整的原生重建有机会消除这些兼容层成本并打开 4，但也可能引入新的 UE/runtime 开销，**收益不是自动成立**。

---

## 2. 候选路线对比

### 路线 A — 纯资源提取 + 玩法完全重写（「OpenMW 式」）
提取全部资源 → 在原生引擎里**从零重写玩法**。
- ✅ 自由度最高、性能上限最高、可彻底离线。
- ❌ 工作量最大：赛车物理、AI、收集品、进度、UI 全部要重写；完整忠实还原属于长期、可能多年级的再开发。
- 适用：作为**长期愿景**，不作为起步。

### 路线 B — 静态二进制重编译（把 main NSO 重编译为 Android ELF）
游戏本就是 AArch64，Android 也是 ARM64，理论上可静态翻译/重编译并替换 NVN2/nn SDK。
- ❌ **effort/reward 最差**：约 122 MiB `.text` 的 stripped UE5+ignition C++（完整 main image 约 159 MiB），NVN2RHI 与 Switch2 平台层已编译进二进制，无源码情况下把 NVN2RHI 换成 Vulkan RHI 近乎不可能。
- 结论：**不推荐**作为主路线（本质上就是 Swap2-Native 在做的事，离线做不会更简单）。

### 路线 C — Cooked 资源运行时重建（原生 UE5.7 壳直接加载 cooked IoStore）
做一个原生 Android UE5.7 Shipping 壳，运行时挂载游戏 cooked IoStore，重建 `hotwheels3`+`ignition` 原生类注册使 cooked 资源可解析。
- ✅ 理论上可保留较多序列化内容，但尚未证明能形成可运行的 Android 游戏。
- ❌ 需精确重建原生类的属性布局与序列化（海量 RE）；**cooked 材质是 `SF_GLSL_SWITCH2` 平台着色器**，Android 需 `SF_VULKAN_*`，而 cooked 材质无图可重 cook。
- 结论：仅作为独立的高风险研究，**不是路线 D 必须演进的终局**；若类布局/材质恢复成本持续超过重写成本，应停止。

### 路线 D — 资源提取 + 原生 UE5 重建垂直切片（**推荐**）
渐进式：先解包+转换资源 → 逆向核心玩法 → 原生 UE5.7 工程（先 Windows 验证、后 Android）重导入资源、重建材质、原生重实现玩法 → 先做出**可驾驶垂直切片**（一条赛道 + 一辆车 + 检查点/计时 + HUD），再扩展。
- ✅ 风险可控、每阶段有可检查产出，性能/自由度可尽早量化。
- ✅ 最大化复用本工程已有资产（容器/Oodle 工具、shader 分析经验、RE 方法学、配置预设）。
- ⚠️ 材质需重建（或用翻译器交叉编译 cooked 着色器，见 §4.4）。
- 结论：**主路线**。下文 §3–§6 全部围绕它展开。

---

## 3. 推荐路线 D 的分阶段计划

> 下列 Phase 0/1 周数是**可行性验证的 timebox**，不是全游戏工期。粗略量级（需 G2 后重估）：首个近似但完整可玩的切片约 **8–18 人月**；完整离线游戏可能是 **4–6 人、2–4 年**量级，TrackEditor/UGC 与联机另计。这些不是实测进度承诺，目的是避免把“能解包”误估为“几个月即可复刻全游戏”。

### Phase 0 — 解包基础设施（1–2 周）
**目标**：先建立完整清单与可复现读取层，再导出一个赛道和一辆车的依赖闭包；不要在没有语义验证前先盲目展开全部 15 GB。

1. **IoStore v8 提取器**（核心工具任务）：
   - 现有 `uepak.Toc` 已能读 v8 头部/chunk 表/压缩块（实测 61,569 chunk 全解析）。
   - 只读调查已按 UE5.7 的固定目录/文件项数组 + string table 结构恢复 **9,997 dirs / 58,769 files / 56,164 strings，末尾 0 残留且路径唯一**：46,640 `.uasset` + 441 `.umap` + 11,686 `.ubulk` + 2 `.ushaderbytecode`。manifest 中的 `.uexp` 没有独立 IoStore chunk，而是 ExportBundleData 的逻辑部分，不能按传统松散三件套机械导出。现有两个 `route_*` 调查脚本的目录布局假设不正确，需修正并加测试。
   - **先用官方工具建立 ground truth**：若有匹配的 UE5.7 工具链，先运行 `UnrealPak.exe IoStore -Describe=<path-to-global.ucas> -DumpToFile=<output.txt>` 检查 package summary 和依赖图；Epic 明确 `.uasset` 头在 Zen Loader 中已转换为优化 package summary，因此不要把 IoStore 当普通文件目录。
   - **再评估语义库**：测试 CUE4Parse/UAssetAPI 对本游戏 UE5.7、Pak v12、UTOC v8、unversioned/native schema 的实际支持；未跑通样本前不宣称支持，缺口再由 `uepak.py` 和自有解析器补。
   - 实测可行性：Downtown 地图 payload 可读 streaming level 引用；Car_041 骨骼/材质引用、DXT1 纹理 metadata + `.ubulk`、ACL 动画引用、BKHD 音频封装均已触达。**尚未完成 actor transform、顶点/索引、纹理 mip/像素、动画轨道或媒体播放转换**。
2. **Pak v12 与数据库**：`route_survey_assets.py` 的 `Pak12` 类已能读 v12 全目录索引（5,173 条），可复用导出 config/字体/本地化/AssetRegistry。优先导出并保留 `db.sqlite3` schema、`Queries.xml` 及表行哈希，先研究 Vehicles/TrackList/Career* 的关联，不直接改原库。
3. **原始二进制分析副本**：从 NUP ExeFS 重新提取原始 `main` 并核对 build ID `e23ebab4466a4e0105140f2196f75e67`；逆向分析使用原始 NSO 段布局，`main.patched.bin` 只用于核对 Swap2 补丁，不能混作无偏移原始 ELF。
4. **产物**：`work/route-native/`（gitignored）下保存 `asset_index.tsv`、`db_schema.sql`、样本资源、原始 ExeFS 分析副本及哈希清单。语义读取优先让 CUE4Parse 直接消费 IoStore，避免手工伪造 `.uasset` 包头。

**决策门 G0**：以 `maps/Tracks/01_DownTown/01_Downtown.umap` + `assets/graphics/Vehicles/Cars/Car_041/` 为根，递归获取所选路线所需 streaming levels、车辆 Skeleton/PhysicsAsset/MatInst/Textures/CusData 和输入引用；读取其地图 actor、车辆数据表、至少一个网格/纹理/材质实例和关键蓝图属性。若只能看到文件名而无法恢复对象语义，继续停在工具层，不进入玩法开发。

### Phase 1 — 资源转换管线（2–4 周）
**目标**：把 cooked 资源转成原生引擎可导入的格式。

| 资源 | 源格式 | 目标格式 | 工具 |
|---|---|---|---|
| 静态/骨骼网格 | UE5 cooked StaticMesh/SkeletalMesh | **glTF 2.0 / FBX** | CUE4Parse 导出 / UE 序列化反解 |
| 纹理 | cooked 平台纹理；`bUseASTCTextures=False`，具体 BC 格式逐资产确认 | PNG/EXR（检视中间格式）→ **ASTC / ETC2**（按 Adreno 能力与画质分档） | 解码/unswizzle + `astcenc`/`etcpak`；显式处理法线、HDR、sRGB |
| 动画 | AnimSequence（ACL 压缩，`ACLPlugin`） | glTF 动画 / UE AnimSequence | ACL 解压 + 重定向 |
| 地图 | `.umap`（441 张，cooked actor 列表） | 原生关卡（actor 变换 + 资源引用） | 解析 World/Level 导出，导出 actor 清单 |
| 音频 | Wwise cooked bank/media（样本已见 `BKHD`，实际 codec 待确认） | WAV/OGG（中间）→ 原生音频或匹配平台 bank | **wwiser/vgmstream** 或 Wwise SDK；事件行为另建 |
| UI | cooked UMG/Slate 资源、字体、locres | 原生 UMG/自研 HUD + 字体/文本 | 图片/字体/文本可复用；**UMG 逻辑和布局需要转换或重建** |
| 材质 | cooked Material/MIC（**无图**） | 原生材质 | 见 §4.4（重建 or 着色器交叉编译） |

**决策门 G1**：先完成最窄三项：**Downtown 所选区域的 actor/transform 可重建、Car_041 顶点/索引可见、至少一张纹理的 mip/像素正确显示**；随后验证骨骼/动画，并让同一资产闭包在 Android 工程显示。地图不能只剩一个合并大网格，必须保留流送分区、资源引用和碰撞数据。

### Phase 2 — 玩法逆向（与 Phase 1 并行，持续）
**目标**：从 main NSO 重建核心玩法逻辑的「规格说明」，指导原生重实现。

1. **数据先于机器码**：先把 SQLite 的车辆、赛道、赛事、任务和解锁关系转换成带外键/引用说明的只读 JSON/表，结合 DataTable、配置和蓝图默认属性恢复规则；机器码只补足数据无法表达的算法。
2. **类地图驱动**：以 `hotwheels3` 与 Ignition 反射类为锚点：
   - 赛道/进度：`TrackEditor`、`WayPointActor`、`WaypointMarkerGroupActor`、`StartingGridModule`、`ignitiongameplay.IgnitionSplineActor`（样条赛道）。
   - 玩法对象：`CollectibleActor`、`CollectibleStickerActor`、`ActivityPortal`、`EventPortal`、`TrafficLightControllerActor`。
   - 赛车/AI/物理：`ignitionracinggame`、`ignitionracingai`、`ignitionphysics`。
3. **反汇编管线**：复用 `work/survey/` 已跑通的方法（capstone + UTF-16/ASCII 字符串锚点 + vtable 定位 + FSM 状态追踪），
   用 `nso2elf.py`/`nso_fnmap.py`/`nso_syms.py` 把 main NSO 转 ELF 导入 **Ghidra/IDA**，按类名/字符串交叉引用定位函数。
4. **优先逆向**：`PhysicsVehicleMovementComponent` 的固定步长、发动机/变速箱/轮胎/悬挂/辅助驾驶，之后才是收集品判定、样条跟随、计时/排名和存档。蓝图能恢复默认属性/字节码的部分先做反编译或人工翻译，不先写通用 Blueprint VM。
5. **产物**：`work/route-native/re/<class>.md` 玩法规格 + 关键常量表 + 输入/状态差分用例。

**决策门 G2**：能实现一辆车自由驾驶、检查点/圈数/计时和最小 HUD；用原版相同输入比较直线加速、制动、稳态转向、漂移、Boost 和跳跃，误差与容差有记录，而非仅凭“感觉差不多”。物理固定步长从原配置/代码确认，渲染分别跑 30/60/120 FPS 时不得改变事件顺序或产生 NaN/爆炸。

### Phase 3 — 原生 UE5.7 垂直切片（先用 Windows 调逻辑，再上 Android）
**目标**：可玩的最小闭环。

1. 建干净的 **UE5.7 C++ 工程**，先以 Windows x64 验证资源和玩法，避免同时调试资源恢复、玩法和 Android 驱动；随后用同一内容构建 Android Vulkan/ASTC 版本。移动渲染器与材质能力以实际 G1 样本为准，不假设 Switch2 桌面渲染配置可直接开启。
2. 重导入 Phase 1 转换的赛道/车辆/纹理/动画；重建材质（§4.4）。
3. 按 Phase 2 规格**原生重实现**玩法类（C++ 或蓝图）：首个完整玩法切片定为 **`Downtown_Track01` + 一辆初始车/DefaultHotWheelsCar 映射 + 3 圈 Time Attack**（DB 记录 `Laps=3 / IsCircuit=1 / Hidden=0 / Stripped=NULL`）；Car_041 可作为前一阶段的资源解析样本，不强制它成为最终试驾车。排除 AI、开放世界、生涯全链、联机、TrackEditor、涂装和分屏。
4. **完全离线，无 EOS**。允许先完成静音驾驶里程碑，再逐步加入所选车发动机/skid 和一组环境事件；Wwise 媒体、事件/RTPC 与 3D 行为分别验收。
5. 实机验证：S23 / Y900 分别记录 game/render/RHI 线程、GPU busy、p50/p95/1% Low、RSS+swap PSS、GPU live bytes、温度和 10 分钟稳定性。先设同画质 30 FPS 质量档，再探索降低材质/分辨率后的 60 FPS 性能档，不预设 1080p60。

**决策门 G3**：垂直切片稳定可玩，并在**同设备、同赛道、同镜头/输入、同画质**下与 Swap2 对照。不能拿一条短赛道的成绩直接对比 boot15 开放世界，也不能把降低画质造成的提升称为纯原生收益。

**规则验收最小集**：无 EOS/MileNet 可完成和重开；跳过 checkpoint 不计圈，反向/漏点与 respawn 不可刷圈/刷时间；暂停不计时；3 圈只结算一次；重开清空临时状态；最佳圈/最佳成绩持久化且异常中断不破坏上一版。固定输入下 checkpoint 事件顺序必须一致，连续速度/位置/姿态/漂移/Boost 遥测先发布误差曲线再确定最终容差。

**继续/停止条件**：建议以同画质 p95 frame time 至少约 15% 的净改善作为承担后续重建风险的投资门（15% 是决策阈值，不是收益预测），同时内存不得更差；若主要目标是源码级自由而非性能，可由用户明确接受后放宽。连续两个门都无实测净收益、关键资源必须逐包手工修复、或驾驶/赛事逻辑长期只能猜测时，停止全量重建，保留工具链和切片成果。

### Phase 4 — 扩展与演进（长期）
- 逐步覆盖更多赛道/车辆/模式；模组工具（自定义赛道导入）。
- 按“短赛事 → AI → 单个开放世界分区 → 生涯/收集 → Track Editor → 联机”的顺序扩展，每项都有独立验收，暂不把联机列入承诺范围。
- 若 UE 移动端的保底开销在 G3 明显阻碍目标，可用已转换的中间资产做轻量 Vulkan + 自研车辆/渲染原型对比；不要为追求理论性能同时维护两套完整游戏。

---

## 4. 关键技术难点与对策

### 4.1 UE 5.7.4 前沿版本 → 外部工具滞后
CUE4Parse/FModel 对 IoStore v8、Pak v12、+1 偏移 chunk 类型（本游戏 type 1=ExportBundleData、8=ShaderLibrary、9=ShaderCode）的支持可能不全。
**对策**：`uepak.Toc` 已验证可读 v8 TOC，项目另有独立 Pak v12 读取逻辑与 `pyooz`，共同作为兜底基座；优先尝试官方 `UnrealPak IoStore -Describe` 与 CUE4Parse/UAssetAPI，缺口处再补自有解析器。

### 4.2 原生 Ignition 框架 + 蓝图 + 数据库 → 必须分层恢复
车辆物理、AI 和大量基础类属于原生 C++；`RaceGameMode`、`TrackEditorBP`、UI 等又使用蓝图，且 SQLite 保存大量静态玩法数据。**对策**：数据库/配置/蓝图优先，原生代码只逆向关键算法，不追求逐指令还原整个 UE/ignition；蓝图占比必须以实际包反序列化和字节码检查为准。

已实测 7,374 B 的 `RaceGameMode.uasset` 含 `ExecuteUbergraph_RaceGameMode`、`ReceiveBeginPlay`、`K2Node_Event_NewPlayer`、`EntryPoint`，并引用 ServerRaceFSM、RacePlayerState、RacePlayerController、CarBP 等；这证明 cooked Blueprint 入口和组合关系保留，**不等于完整 Kismet 指令流或编辑器节点图已恢复**。原 main 没有可用游戏内部 dynsym/常规 RTTI 和 `.nss`，但 UE 反射类/属性/RPC 名可定位注册和虚函数，需按 build ID 定向分析。

### 4.3 纹理 BC → Android
Adreno 通常不能直接使用这些桌面 BC 格式，需要解码、重打包并重烘焙 mip/流送策略。**BC7 与 ASTC 4×4 都是 8 bpp，不会自动减半内存；ASTC 6×6 约 3.56 bpp，但属于有损质量/体积权衡**。内存收益必须连同 mip、RT、网格、音频、swap PSS 一起测量，不能把纹理转码宣传成必然的大幅节省。

### 4.4 材质无 cooked 图 → 两条子路
- **D-1 重建材质**：用提取的纹理和 Material Instance 参数在原生引擎重建 PBR 材质。先做基础光照/车辆/道路，特殊材质逐项对照；工作量与画质差距必须按实际材质评估。
- **D-2 着色器交叉编译**：现有 SPIR-V 可供自研 Vulkan 管线或语义分析参考，但其 DMSH 描述符 ABI、PSO、输入输出和 Turnip 特化变体**不是 UE Android 材质插件的即插即用替代品**。若走此路，必须另写绑定/顶点/PSO 适配层并逐材质验收。
- **建议**：垂直切片用 D-1 快速见效；D-2 仅在确有自研渲染需求时单独立项，不作为 UE 重建的依赖。

### 4.5 Wwise 音频
**对策**：先解析 BKHD 的 Event→Action→Media 和实际 codec，用 wwiser/vgmstream 验证媒体；随后重建发动机 RPM、skid、Boost、3D attenuation、bus/effect 和音乐转场。vgmstream 只给媒体，不会自动恢复 Wwise 行为；若使用 Android Wwise，需匹配版本、平台 bank 和授权。

### 4.6 法律
仅个人互操作/研究；解包产物全部 gitignored，**不入库、不分发**；沿用仓库现有 Legal Notice。

---

## 5. 验证指标（不预设性能结论）

| 指标 | 翻译层参考基线 | 原生路线验收方式 |
|---|---|---|
| 开放世界帧率 | boot15 S23：28.8–29.1 FPS，GPU p50 32.08–32.20 ms，frame 5400 窗口 p95 34.48 ms；稳定段 replay recording 25.44–26.72 ms | 后续开放世界同分区/路线/输入比较 p50、p95、1% Low 与各线程/GPU critical path；短赛道先建立自己的 Swap2 对照 |
| 内存 | RSS 约 0.9–1.1 GiB，swap PSS 约 2.4–2.6 GiB，pools/images/staging 另有账本 | 同场景比较 resident+swap PSS、GPU live bytes、峰值与 10 分钟 OOM/major-fault 情况；不设“ASTC 必然减半”假设 |
| 温度/功耗 | boot15 SoC 64.5°C | 同环境温度、同时长与同画质比较，不能只对比瞬时温度 |
| 自由度 | 二进制 cut/cave 与配置 overlay | 可编译的玩法源码、数据驱动车辆/赛事、可导入自定义赛道、无 EOS 的离线存档 |
| 保真度 | 原版代码与翻译后的原渲染 | 物理差分用例 + 固定镜头画面对照；材质重建与原版不同时将差异明示 |

> 只有 G3 之后的实测结果才能填写“提升百分比”。60 FPS 是性能档的探索目标，不是根据当前数据推导出的承诺。

---

## 6. 立即可执行的下一步（无需等待决策）

1. **固化正确的 IoStore 目录解析**，产出 `iostore_files.tsv` 全量包清单，并用 58,769 条路径与若干 chunk ID 做回归测试。
2. **导出 SQLite schema 与样本行关系图**，先选定一辆车、一条短赛事及其配置/资源引用；这是成本最低的玩法恢复入口。
3. **评估 CUE4Parse 对 UE5.7 的实际支持**：直接加载本游戏 IoStore，记录缺口；未实测前不宣称支持。样本依赖闭包导出后再决定是否全量解包。
4. **建立 Swap2 行为/画面 oracle**：对同一条短赛道录制输入、状态、截图、CPU/GPU/RSS+swap 账本，供原生版本差分；保留 boot15 路线，不在新路线验证前破坏它。
5. **扩展 RE 管线到玩法类**：从原始 NSO 建 ELF/Ghidra 项目，先定位 `PhysicsVehicleMovementComponent` 与竞速规则，避免一开始反编译整个 `main`。
6. 把本次普查脚本与产物整理到 `work/route-native/`（gitignored），与翻译层工作区隔离；现有并发调查脚本未稳定前不要相互覆盖。

---

## 附：本次调查材料（游戏解包产物保持在 gitignored 目录）
- `Manifest_UFSFiles_Switch2.txt`（112,563 文件全清单，已提取）
- `pak/hotwheels3/AssetRegistry.bin`（68.7 MB，类地图来源）
- `pak/hotwheels3/hotwheels3.uproject` + 207 个 `.uplugin`（插件架构）
- `work/survey/route_survey_assets.py` / `work/survey/route_asset_census.py`（调查试验脚本；其 IoStore 目录布局假设已证明不正确，需按本报告确认的结构修正后再作为可复现工具）。
- 可行性证据：代表性 ExportBundleData/BulkData 经 `pyooz` 解码成功，已触达 Downtown streaming 引用、Car_041 骨骼/材质引用、DXT1 metadata+bulk、ACL 引用和 BKHD；**尚未证明顶点/像素/动画/媒体的高层转换**。

---

## 7. 外部工具与官方资料

- [Epic：Zen Loader in Unreal Engine 5.7](https://dev.epicgames.com/documentation/en-us/unreal-engine/zen-loader-in-unreal-engine?application_version=5.7) — `.utoc/.ucas` 的 package summary、bulk/shader、依赖图与 `UnrealPak IoStore -Describe`。
- [Epic：Working with Cooked Content 5.7](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-cooked-content-in-the-unreal-engine?application_version=5.7) — 仅适用于 Windows cooked content，资产只读，不能正常打开材质/网格编辑器，Blueprint/Niagara 有已知问题；它不是 Switch2→Android 的直接加载方案。
- [CUE4Parse](https://github.com/FabianFG/CUE4Parse) / [UAssetAPI](https://github.com/atenfyr/UAssetAPI) — 资源语义解析的起点；本游戏版本、IoStore 和 native schema 支持必须以 G0/G1 实测为准。
- [Ghidra DecompileResults](https://ghidra.re/ghidra_docs/api/ghidra/app/decompiler/DecompileResults.html) — 用于逐函数恢复算法和常量，不会自动还原完整可编译 UE 工程。
- [Wwise：Generating SoundBanks](https://www.audiokinetic.com/en/public-library/2025.1.10_9233/?source=Help&id=generating_soundbanks_for_project)、[wwiser](https://github.com/bnnm/wwiser)、[vgmstream](https://github.com/vgmstream/vgmstream) — 分别用于理解平台 bank、解析事件结构和媒体解码；vgmstream 不等于 Wwise 实时事件引擎。

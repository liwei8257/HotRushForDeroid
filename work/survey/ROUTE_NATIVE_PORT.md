# 原生移植 / 逆向路线调研与方案（`0400DBB02626E000`，2026-12-29）

> 目的：评估「绕开 Swap2-Native 翻译层，通过解包资源 + 反编译玩法代码做原生移植」这条路线是否可行、代价多大、应该怎么分阶段推进。本文所有数字来自对 `.nup` 的实测普查（脚本见 `work/survey/route_survey_*.py`），不是估算。

---

## 1. 调查结论（硬数据）

### 1.1 容器与加密：完全开放
| 项 | 实测 |
|---|---|
| `.nup` | `C:\Users\new\Downloads\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup`，14.89 GB；10 个 DLC 均为空授权 |
| 加密 | **无**。pak / IoStore 均未加密，AES key 不需要 |
| 压缩 | Oodle（项目 `.venv` 内 `pyooz` 已可解） |
| `pakchunk0-Switch2.pak` (Pak v12) | 5,173 条：3,438 `.res`、424 `.png`、320 `.svg`、278 `.sav`、207 `.uplugin`、125 `.locres`、112 `.ini`、1,253 字体、`AssetRegistry.bin` 68.7 MB |
| `pakchunk0-Switch2.utoc/.ucas` (IoStore v8) | 61,569 块：**47,081 Package（.uasset）**、11,686 Export（.uexp）、2,799 ShaderCode、2 ShaderLibrary、1 ScriptEx；64 KiB 块 |
| 着色器 | 2 个 NVN2 库，42,919 个着色器——**已被现有项目完整翻译并验证**（`dmsh_vk.lib`） |

### 1.2 代码构成：玩法是 C++，不是蓝图
| 项 | 实测 |
|---|---|
| `main` NSO | `.text` 122 MiB，UE 5.7.4 + 全部游戏模块静态链接，无符号 |
| 项目原生模块 | `hotwheels3`、`hotwheels3editor` + **Milestone 自研 Ignition 框架 17 个 C++ 插件**：`ignitioncore / gameplay / racinggame / racingai / physics / path / camera / audio / audiowwise / graphics / rendering / network / online / services / ui / umg / gamesettings / mind` |
| 内容引用的原生类 | **`/Script/hotwheels3.*` 1,215 个**（FSM 状态、车辆元素、AI 行为、各类 Manager/Actor/Config/Widget），`/Script/ignition*` 185 个 |
| 蓝图生成类（`*_C`） | **241 个** |
| 结论 | 玩法逻辑 ≈ 95% 在编译后的 AArch64 里。蓝图只是内容层（拾取物 `CollectibleGearActorBP`、UI 页面等），其父类全是原生类（如 `/Script/hotwheels3.CollectibleActor`） |

### 1.3 内容规模
| 项 | 实测 |
|---|---|
| AssetRegistry 中 `/Game/` 包名 | 5,477 个；`/Game/assets/` 4,995、`/Game/maps/` 400（`Tracks/`、`menu/`、`Limbo/`） |
| 中间件 | Wwise（`AkAudio`）、Niagara、PCG、Landscape、LevelSequence、Enhanced Input、MetaHuman/RigLogic、ACL 动画压缩、Datasmith/GLTF 导出插件（编辑器残留） |
| 渲染特性（DefaultEngine.ini） | **Nanite、Virtual Shadow Maps、Virtual Texture + RVT、Mesh Distance Fields、Skin Cache**、LocalExposure——桌面级特性全套 |
| 纹理/着色器平台格式 | Switch 2 专属着色器格式（`SF_GLSL_SWITCH2`），纹理格式未从 ini 确认（预计 ASTC，Adreno 可直接解码；**待验证**） |

### 1.4 关键阻碍：UE 5.7 的新包格式
- 5.7 的 cooked Package 块**不再是经典 `FPackageFileSummary`**：开头是紧凑头 `{0, size, headerSize, 0}` + PackageFlags + 段偏移 + 16 字节 GUID，FName 批次以「u16 长度数组 + 拼接字符串 blob」存储，`0x9E2A83C1` 标签只出现在块尾 4 字节。
- `AssetRegistry.bin`（版本 22）同样改用了「长度数组 + blob」的名字/值批次。
- **后果：umodel/UEViewer、UAssetGUI/UAssetAPI、FModel 都无法读取 5.7.4 的资源**。任何解包、改资源、导出的工作，前提都是先自己写一个 5.7 包解析器（项目已有 pak v12 读取器、IoStore TOC 读取器和 Oodle 解码，可在此基础上补齐）。
- IoStore 目录索引也改成了 trie 式布局（未解析），包名需通过 AssetRegistry 或包摘要获取。

### 1.5 现有路线（Swap2-Native）的真实瓶颈
- boot15 在 S23 上：GPU p50 = 32 ms（开放世界）、19.97 ms（车库），**游戏自身锁 30 FPS**；CPU 回放已降 8×，着色器翻译已基本无损。
- 即：**剩余瓶颈是「移动 GPU 渲染桌面级内容」本身**，不是翻译层。原生移植若不降级内容（Nanite/VT/阴影/贴图），帧率提升空间有限；真正的收益来自：解锁帧率、动态分辩率、按移动端重做 LOD/贴图——这些大部分**不需要**移植就能做到（见 §3）。

---

## 2. 路线比较

| 路线 | 做法 | 能得到什么 | 代价 / 风险 | 结论 |
|---|---|---|---|---|
| **A. 维持翻译层** | 现有 Swap2-Native + `_P.pak` ini overlay + 二进制 cut | 已可玩，29 FPS | 天花板 = 移动 GPU；自由度受限于 cvar/ini | 保留为基线 |
| **B. 资产级 Mod（UE 感知）** | 自写 UE 5.7 包解析/回写器，改 DataTable / DataAsset / 蓝图字节码 / 贴图，打 `_P.pak` overlay（机制已验证可挂载） | **自由度**：车辆参数、赛道配置、奖励、UI 文案、甚至贴图替换；0 性能开销 | 中：需先写 5.7 解析器（1–2 周） | **短期主路线** |
| **C. 逆向原生逻辑（Ghidra）** | `nso_image` → ELF → Ghidra + UE 反射名恢复（1,400 个类名/属性/函数名都在二进制里） | 理解 30 FPS 锁定、物理步进、在线校验逻辑；定位可安全 cut 的热点 | 中：122 MiB `.text`，自动分析需 32 GB 内存或分模块 | **与 B 并行**，服务于 A/B/D |
| **D. 纯原生 Android 移植** | UE 5.7.4 源码版 → Android Vulkan 项目；重实现 `hotwheels3` + Ignition 全部原生类（否则 cooked 资源无法加载）；或解包资源重导入、重做材质/蓝图/关卡 | 理论最高性能与自由度 | **极高**：1,400 个原生类、241 个蓝图只能读不能编辑、400+ 地图名需重建、Nanite/VT/Lumen 内容需为移动端重做；UE 源码版需 Epic 授权 + 数百 GB 磁盘 | **不做主线**，仅做「切片验证」作为长期门控 |

---

## 3. 推荐技术路线（分阶段，每阶段有验收）

### 阶段 0：零成本性能实验（1–2 天，先做）
利用已验证的 `UE_CVAR` / `_P.pak` overlay 机制，不写新代码：
1. 解锁帧率：`t.MaxFPS=60` / `DM_FPS_TARGET=60`，观察物理、计时器、动画是否与帧率绑定（竞速游戏常见风险）。
2. 动态分辨率：`r.DynamicRes.MinScreenPercentage` / `r.ScreenPercentage` 范围测试。
3. Y900（Adreno 830）5 分钟开放世界验收（HANDOFF 已排期）——这一步同时回答「GPU 余量有多大」。
> 产出：判断「解锁 60 FPS」是否安全；若安全，这就是最大的单项性能收益。

### 阶段 1：UE 5.7 包解析器（1–2 周）——B、C、D 的共同前提
- 在 `work/survey/route_survey_packages.py` 基础上完成：紧凑包头 → 名字批次 → 导入/导出表 → 属性标签化序列化（`DataTable`、`PrimaryDataAsset`、`Blueprint` 字节码）。
- 验收：读出一张车辆 DataTable 的全部行并与注册表标签对得上；导出 1 张 Texture2D 的像素。
- 顺手解析 AssetRegistry v22（名字/值 blob + 记录），得到完整「包 → 类别」清单。

### 阶段 2：资产 Mod 闭环（1 周）——证明「自由度」
- 回写器：修改后的包写入 `pakchunk0-Switch2_P.pak` + 伴生 `.utoc/.ucas`（项目 `build_overlay_paks.py` 已能生成 Pak v12 + IoStore v8 overlay）。
- 验收：改一辆车的加速/极速 DataTable 行，实机生效；替换一张 UI 贴图实机生效。

### 阶段 3：Ghidra 逆向原生逻辑（并行，持续）
- 工具：Ghidra（本机未装）+ UE 反射恢复脚本（按 `FName` 池与 `/Script/hotwheels3.` 字符串定位类注册与函数表）。
- 目标函数：帧率锁定、固定步长物理、EOS 登录 FSM（`work/survey/` 已有 41 个 capstone 调查脚本可直接吸收）、`IgnitionVehiclePhysics`。
- 验收：给出 30 FPS 锁定的精确位置与安全的 cut/patch 方案；产出可读的 `hotwheels3` 类/函数映射表。

### 阶段 4：原生移植切片验证（门控，2–4 周）
只有 0–3 阶段完成且仍想要原生版时启动：
- 安装 UE 5.7.4（需 Epic Games Launcher，本机未装），建 Android Vulkan 空项目。
- 用阶段 1 解析器导出：1 辆车（SkeletalMesh + 动画 + 物理 Tuning）、1 段赛道（StaticMesh + Landscape）、对应材质参数 → 重导入编辑器。
- 验收：Android 真机上跑通「一辆车在一段赛道上物理行驶」，记录帧率/内存，与翻译层对比。
- 若收益 < 2× 或内容重建成本不可接受，停止 D，把资源投入 B/C。

---

## 4. 工具链缺口
| 需要 | 现状 | 备注 |
|---|---|---|
| Ghidra / IDA | **未安装** | Ghidra 11 + JDK 17 即可；`nso_image()` 已能把 NSO 转 ELF |
| UE 5.7.4 源码版 | **未安装**（无 Epic Launcher） | 仅阶段 4 需要；≈100 GB + Android SDK/NDK |
| umodel / FModel / UAssetAPI | 未安装，且**不支持 5.7 格式** | 由阶段 1 自写解析器替代 |
| pak v12 读写、IoStore 读取、Oodle | **已有**（`extract_all.py`、`uepak.Toc`、`pyooz`） | 缺 IoStore 目录索引与写入器 |
| capstone | 已有（`.venv`） | 用于轻量反汇编；深度分析转 Ghidra |

## 5. 法律与边界
- 与仓库现有声明一致：本机分析合法持有的 `.nup`，不提交任何游戏资源、解包产物、密钥；所有输出留在 gitignore 的 `work/survey/route_survey_out/`。
- 原生移植（路线 D）即使技术上成功，也只能自用，不能分发。

## 6. 一句话结论
**这个游戏的"玩法"不在资源里，而在 122 MiB 的 AArch64 代码里（1,215 + 185 个原生类 vs 241 个蓝图）**。所以"解包 + 反编译玩法代码再原生移植"在工程上是以年计的重写；可行的逆向路线是：**先用 overlay 解锁帧率 → 写 UE 5.7 包解析器做资产级 Mod（自由度）→ Ghidra 逆向关键逻辑（性能与安全 cut）→ 仅在切片验证收益足够时才考虑原生移植**。

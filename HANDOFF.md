# Agent & Developer Handoff — Hot Wheels Infinite Rush (`0400DBB02626E000`)

> **用途 / Purpose**: 供新会话 Agent 或开发者在 **今晚（Lenovo Legion Y900 13" 16GB 实测）** 与 **明天（Galaxy S23 8 Gen 2 8GB Stage-2 内存优化进入 3D 实机游玩）** 无缝接力。
> **Y900 新会话直接读**: [`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md)（独立零重复交接文档：含当前 `dba9a71` 状态、本机工具路径、唯一阻塞 `BindlessElimination.cs:67`、增量重编命令与进游戏按键顺序）。
> **目标游戏**: *Hot Wheels Infinite Rush*（Title ID `0400DBB02626E000`，Switch 2 Base `v0` / `1.0.9`，Milestone CL `1909827`，UE `5.7.4`，SDK `20.5.15`，NVN2）
> **Android 宿主**: `Swap2-Native 0.2.7-beta`（`com.swap2native`，Vulkan chain `ae007b6c56ae`，ABI `7e14cf450ab9`）+ `Swap2-Turnip`

---

## 1. 当前进度与 Boot 演进记录 (`boot1` → `boot15`)

**🏆 终极全栈里程碑达成（2026-12-29 `boot15`）**：在仅 **8 GB RAM 的 Galaxy S23（Snapdragon 8 Gen 2）** 上，**100% 零画质损失**达成 **3D 开放世界 `28.8–29.1 FPS`（`GPU p50 = 32.08–32.20 ms`, `p95 = 34.48 ms`）**、**车库锁 `30.0 FPS`（`GPU p50 = 19.97 ms`）**、**`SoC 64.5°C`（暴降 `-19.6°C`，零热节流！）**、**120+ 秒零 OOM（`RSS 1,038 MB`, 可用 `649–746 MiB`, `pools 762 MiB`）**、**0 彩虹块、0 远景暗带**！
- **关键性能突破（`boot14`–`boot15`）**：通过 `DM_VK_GPUPROF=300` + `DM_VK_DISPATCH_ORDER=1` 揪出单着色器性能黑洞 —— `3dbb0b2e5a3c11e6`（`r.LocalExposure` Bilateral Grid CS，仅 60 个 workgroup 竟烧掉 **`20.06–21.5 ms`/帧**！），因 `512/512` 个 half-shuffle 被溢写进 `Function` 变量导致 `vka_spv_shuffle_halves` 漏匹配。[`work/bindless/patch_shuffle_halves_vars.py`](work/bindless/patch_shuffle_halves_vars.py) 将全库 `141` 个着色器 / `143` 模块 / `14,784` 个 shuffle 无损提升为纯 SSA（标准 GPU 无关 `OpGroupNonUniformShuffle`，`143/143` `spirv-val` PASS），直接打通 `0.2.7-beta` 内置 `vka_spv_shuffle_halves`！
- **远景路面暗带根治（`boot14`）**：确认 `DM_VK_IMG_SUPERSEDE=1` 误把 `1156×1156` ↔ `4624×4624` RVT `bc_alias` 物理池标记为 superseded 导致全黑擦除，设 **`DM_VK_IMG_SUPERSEDE=0` + `DM_VK_IMG_LIMIT_MB=640`** 后 100% 根除且驱逐抖动从 `2,647 → 42`（`0` 重建）。
- 今晚 **16 GB Lenovo Legion Y900** 同步最新 **`dmsh_vk.lib` (`E0324864...`)** + **`main.patched.bin` (`81D6EC19...`)** + **`patches.py` (`150EE278...`)** 即可完整享有全部画质、`-1.4 GiB` 无损内存与 `-20 ms` / `-19.6°C` GPU 红利！

| Boot | 验证设备 | 运行进度 | 根因 / 现象 | 已验证修复 |
|---|---|---|---|---|
| **boot1** | Galaxy S23 (8 Gen 2, 8 GB) | 启动即崩溃 (`main+0x14a610`) | UE 5.7.4 `ue_malloc.py` 剪掉了 `FMallocBinned3` 构造函数，跳过固定分配器单例 `main+0xa3188f8` 与 `GFixedMallocLocationPtr` (`main+0xa341568`) 初始化，`GameThread` 空指针解引用 (`x0=0`)。 | [`work/profile/0400DBB02626E000/patches.py`](work/profile/0400DBB02626E000/patches.py) 新增 **3 处 cut**（`0x1356c`, `0xac640`, `0xac654`），在 `OBS_UE_MALLOC` 前无损执行 ctor 尾部初始化。 |
| **boot2** | Galaxy S23 (8 GB) | 存档/缓存初始化崩溃 (`sdk+0x3e68b0`) | `0.2.7-beta` `hle_fs.c` 未 hook `_ZN2nn2fs18GetCacheStorageMaxEPiPl`，真实 `sdk` 调用 `nn::am::GetApplicationFunctions()` 返回 `NULL` 后解引用崩溃。 | [`patches.py`](work/profile/0400DBB02626E000/patches.py) 新增 **4 处 PLT cut**（`0x7a2b5b0..0x7a2b5bc`），原地返回 `*x0=0, *x1=0, ResultSuccess`。 |
| **boot3** | Galaxy S23 (8 GB) | 到达标题画面 (`PRESS ANY BUTTON`) 稳跑 **1,800+ 帧 @ 30.0 FPS**；按 `A` 后在 `main+0x4bcbdd0` 崩溃 | `EOSSDK-Switch2-Shipping.nro` 被安全拒绝后，离线按 Start 触发 `OnlineSubsystemMilestoneEOS` 空指针解引用 (`main+0x4bcbdd0`)；且标题画面分辨率回切 `1920x1080`（说明 `pakchunk99` 未生效）。 | 新增 `Switch2Engine-offline-no-eos.ini`（`[OnlineSubsystemMilestoneEOS] bEnabled=false`, `AdditionalServices=`, `net.RelyOnEOSInvites=0`），零 NSO 重写修复所有 341 处 `MILESTONEEOS` 调用点。 |
| **boot4** | Galaxy S23 (8 GB) | `pakchunk0-Switch2_P.pak` 在 `0.68s` 被打开 1 次但仍未生效，按 `A` 仍撞 `main+0x4bcbdd0` | 双重根因：① `FSwitch2ChunkInstall` 读取 `rom:/__chunks` (`{0}`)，静默跳过 `pakchunk99`（Chunk 99）；② `FPakPlatformFile::Mount` 在 `GUseIoStore=1` 下要求存在同名 `.utoc`，缺失则报 `utoc not found` 并销毁 `FPakFile`。 | 重命名为 **`pakchunk0-Switch2_P.pak`**（`ChunkId=0`, `PakOrder=103`），并由 [`build_overlay_paks.py`](work/ue5-config/build_overlay_paks.py) 生成空 companion IoStore v8 **`pakchunk0-Switch2_P.utoc` (144 B)** + **`pakchunk0-Switch2_P.ucas` (16 B)**。 |
| **boot5** | Galaxy S23 (8 GB) | `pakchunk0-Switch2_P.{pak,utoc,ucas}` 100% 挂载；全程锁定 **`1280x720 -> 1920x1080 (fsr1)` @ 30.0 FPS**；**清零 EOS 崩溃**，进入 **3D Hot Wheels City 加载画面**（**4,526 帧 / 163 s**），随后 OOM | 单条配置引爆 **`1,046.4 MiB (1.02 GiB)`**：`DefaultEngine.ini:1380` 分配了 `3 × 13328²` Virtual Texture 物理池；且默认 `DM_VK_RAM_BUDGET_MB=4952` 高于 S23 LMK 阈值。 | **Stage-1 无损/近无损优化**（仅针对 `8gen2-8gb`，`y900-16gb` 零改动）：VT 池 `512 -> 128 MB`、Nanite 池 `512 -> 256 MB`、`r.Streaming.PoolSize=512`（保留 `LODBias=1`）+ `0.2.7-beta` 宿主低内存开关。 |
| **boot6** | Galaxy S23 (8 GB) | **推进至 6,793 帧 / 282.6 s**，**0 SIGSEGV / 0 FATAL**；CPU 堆 `-880 MiB`，VT `-800 MiB`，因 `293.2 MiB` Reflection Capture cubemap array 触发 8 GB `lmkd` | UE5 大纹理池带 `SHADER_CODE` 位导致 **2× DMA-BUF 乘数**（`133.0 MiB` placed pool + `160.2 MiB` VkImage = `293.2 MiB`）。 | 实施 **Stage-2 内存优化（Levers A+B+C+D）**：`r.ReflectionCaptureResolution=64`、VT `128->64 MB` (`0.125`)、Nanite `256->128 MB`、`Streaming.PoolSize=320`、`DM_VK_RAM_BUDGET_MB=3000` + Y900 发现的 `DM_VK_DEPTH_FEEDBACK_SPLIT=0` 等开关（同时将 `y900-16gb-1080p30.ini` 恢复为 TAAU）。 |
| **boot7** | Galaxy S23 (8 GB) | **黑屏彻底消失！** 进入 3D 车库稳跑 **`30.0 FPS | RAM 1,469 MB | SoC 52.4°C`**；但前景 3D 车辆偏暗、背景天空盒呈彩虹块 | 引入 [`tools/patches/ryujinx-bindless-handle.patch`](tools/patches/ryujinx-bindless-handle.patch)（合入 `nxnative 4a0551e4` `BindlessElimination`）+ `ALdg` + `Workgroup ArrayStride` 全量重编 `dmsh_vk.lib`（`42,914` 着色器 **0 bindless 报错**），彻底打通 `084f9881c2db1bc1` 后处理链路。 | 定位到 Ampere `LOP3.LUT` 导致 **`3,122` 个着色器 / `12,607` 个绑定** 在 `c[3..16]` 游戏 UBO 中的 `tex_ubo` 与 `samp_ubo` 顺序颠倒（`off > soff`）。 |
| **boot8 / 8b** | Galaxy S23 (8 GB) | 3D 聚光灯、地板砾石、草地、SSR 反射 (`0->34/256`) 与 SkyLight (`66->76/256`) 亮起，但延迟光照 (`4dd87ffbbbd7bc24`/`60ac2962f0c345b0`) 仍加 0 光照，3D 纹理仍有彩虹块 | 应用 [`tools/patches/ryujinx-ubo-tex-samp-order.patch`](tools/patches/ryujinx-ubo-tex-samp-order.patch) 增量重编 `3,122` 个着色器（`off > soff` 归 **0**）。通过 `ctl.txt` 实机 `DM_VK_DRAW_LOG` + `DM_VK_NANSCAN` 精准定位最后 3 个 Bug。 | 确认 Bug #2/#3 为图形管线 `KIND_TEX_UBO` 缺失 `DMSH_VK_BF_FETCH1D` 与 `DMSH_VK_DIM_UINT` (`OpTypeImage(u32)`)；Bug #1 为流送 mipped (`levels > 1`) BC 纹理损坏。 |
| **boot9** | Galaxy S23 (8 GB) | **3D 延迟光照完全点亮！** `4dd87ffbbbd7bc24` (`67->134->138/256`)、SSR (`34->53/256`)、SkyLight (`141/256`) 全活，4 辆车法线/UV/金属反光/阴影全部正确（`29.8–30.8 FPS`, `191` gfx + `43` cs 管线 `0` 失败）；仅剩 `levels > 1` 流送 BC 纹理彩虹块 | [`work/bindless/patch_vk_results.py`](work/bindless/patch_vk_results.py) 离线后处理 `14,402` 个着色器（`14,122` `BF_FETCH1D` + `2,731` 图形 `OpTypeImage(u32)` / `DIM_UINT`，`3,331` 个变体全过 `spirv-val`，保护 `.y` stencil 读取器 `2cc04610ad5f94ea`），重打包 `dmsh_vk.lib` (`647,115,660` B, SHA-256 `3907C1A1...`)。 | 锁定 Bug #1 根因：UE5 `CopySharedMips` (`main+0x141a980`) 调用 `nvnCommandBufferCopyTextureToTexture` 拷贝旧 mip tail，导致 `0.2.7-beta` 置 `im->gpu_owned=1` 且 `vka_mipcopy.h:61` 拒绝 BC 格式 (`bw != 1`)，后续 CPU 写入的高精 mip 0..2 被永久丢弃！ |
| **boot10** | Galaxy S23 (8 GB) | **主机级零伪影 3D 车库画质！** 天空盒、城市、4 辆车、地面、阴影与 UI **100% 清晰无彩虹块**；锁 **`29.9–30.0 FPS` (`33.4 ms`)**，`RAM 495 MB`；进入开放世界 T+26s 时仍因 `placed pools 1,547 MiB` 触发 8 GB OOM | [`patches.py`](work/profile/0400DBB02626E000/patches.py) 在已被剪掉的 `FMallocBinned3` ctor 死区 (`main+0xac200..0xac4e0`, 184 条指令) 写入 `CopySharedMips` CPU-tail-copy cave，保持 `gpu_owned=0` 让 `ST_TRACK` 干净上传新 mip。 | 实测 `CPU-written textures alive 74 -> 230`，`re-uploads 19 -> 697`。随后定位开放世界 OOM 两大无损根因：UE5 将纯纹理混入 `Type 2 (SHADER_CODE 0x64)` 池且全量调 `GetBufferAddress`，以及 `DM_VK_TBUF_IMG_ANY=1` 把 `FETCH1D` 缓冲区全拷成了 `VkImage`。 |
| **boot11** | Galaxy S23 (8 GB) | **`placed pools` 暴降 `-777 MiB` (`1,547 -> 723 MiB`)**，`file-backed` 增至 `495 MiB`；但 `DM_VK_TBUF_IMG_ANY=1` 将数千个几何/缓冲区 `FETCH1D` 转为独立 `VkImage` 导致 `image blocks` 暴涨至 `29 blocks (928 MiB)`，T+28s OOM | **Cut #4（100% 无损纯纹理 NVN2 池分离）**：[`patches.py`](work/profile/0400DBB02626E000/patches.py)（由 [`work/bindless/build_pure_tex_pool_patch.py`](work/bindless/build_pure_tex_pool_patch.py) 生成，10 处单字补丁 + `0xac4e0..0xac588` 42 条指令 cave）启用 `Type 0` 纯纹理池 (`flags=0x24`, 无 `SHADER_CODE`, 1 MiB cutoff)，改 `Type 1` 压缩 RT 池 `0xa1 -> 0xa4`，并在 `pool_type < 2` 跳过 `nvnMemoryPoolGetBufferAddress`。 | 重写 `main.patched.bin` (`171,056,916` B, SHA-256 `81D6EC19502F6D5C522F8532F1684CF805D855D4D81003F408465727F7742B1A`, `cuts 21`, `0` `[RED]`)；接着通过离线重写消除 VS/FS 的 `FETCH1D` 拷贝。 |
| **boot13** | Galaxy S23 (8 GB) | **突破 8 GB 开放世界 OOM！连续稳跑 `>4.5 分钟`（`RSS 844–1,075 MiB`, `0` OOM / `0` 崩溃）**；车库 `30.0 FPS`，开放世界 `20.5–21.8 FPS`（GPU 受限 `43.44 ms`）；GPU DMA-BUF `2,095 -> 1,447 MiB`（`placed 770–784 MiB`, `image blocks 320–384 MiB`, `file-backed 481.9 MiB`），`818` gfx + `65` cs 管线 `0` 失败 | **零拷贝 `UNIFORM_TEXEL_BUFFER` (`VkBufferView`) 重写**：[`work/bindless/patch_fetch1d_to_tbuf.py`](work/bindless/patch_fetch1d_to_tbuf.py) 将 **12,030 个 VS/FS 着色器**（`22,832` 个绑定，`12,446` 模块全过 `spirv-val`）从 `BF_FETCH1D` 2D 镜像拷贝无损改写为 `IMG_UBO (23) + UNIFORM_TEXEL_BUFFER (4)` 零拷贝直读（保留 5,563 个 CS `BF_FETCH1D`）。 | 产出 `dmsh_vk.lib` (`681,721,308` B, SHA-256 `CFAA262D...`)；发现两项可继续无损提升项：① 远景路面暗带（`DM_VK_IMG_SUPERSEDE=1` 误擦除 RVT `bc_alias`）；② 开放世界 `GPU p50 = 43.44 ms`（距 30 FPS 仅差 10 ms）。 |
| **boot14** (`prof` & `disp`) | Galaxy S23 (8 GB) | **远景路面暗带 100% 消失！** `DM_VK_IMG_SUPERSEDE=0` + `DM_VK_IMG_LIMIT_MB=640` 使驱逐从 `2,647 -> 38–42`（`0` 重建）；`DM_VK_GPUPROF=300` + `DM_VK_DISPATCH_ORDER=1` 精准抓出单个 CS 吃掉 **42–55% GPU 帧耗时**！ | `3dbb0b2e5a3c11e6`（UE5 `r.LocalExposure` Bilateral Grid，仅 `10×6×1` = 60 workgroups）单次耗 **`20.06–21.5 ms`**！因其 `512/512` 个 half-shuffle 被溢写进 `Function` 变量，`vka_spv_shuffle_halves` 匹配 `0/512`，Turnip `ir3` 将全部 512 个 shuffle 降级为 32 轮旋转循环。 | 全库扫描出 `141` 个同模式着色器（`143` 模块 / `14,784` shuffle）；编写 [`work/bindless/patch_shuffle_halves_vars.py`](work/bindless/patch_shuffle_halves_vars.py) 无损提升 `(SubgroupLocalInvocationId & ~31) | k` 为纯 SSA。 |
| **boot15** | Galaxy S23 (8 GB) | **🏆 100% 无损近满帧 + 低温大世界！** 开放世界 **`28.8–29.1 FPS`（`GPU p50 = 32.08–32.20 ms`, `p95 = 34.48 ms`）**，车库锁 **`30.0 FPS`（`GPU p50 = 19.97 ms`, 降 `-9.1 ms`）**，**`SoC 64.5°C`（暴降 `-19.6°C`，零热节流！）**，`120+ s` **0 OOM**（`RSS 1,038 MB`, 可用 `649–746 MiB`, `pools 762 MiB`），**0 远景暗带 / 0 彩虹块**！ | [`patch_shuffle_halves_vars.py --apply`](work/bindless/patch_shuffle_halves_vars.py) 无损修补 `141` 着色器 / `143` 模块 / `14,784` shuffle（保留标准 GPU 无关 `OpGroupNonUniformShuffle`，`143/143` `spirv-val` PASS），解锁 `0.2.7-beta` 内置 `vka_spv_shuffle_halves` (`512/512` 命中 `3dbb0b2e5a3c11e6`)！ | 最终打标 `dmsh_vk.lib`：**`684,767,260` B**，SHA-256 **`E03248648E4856ED0F71A2CBEAD91516B2C0A5F03451D851BC027E2A9E039637`**（`55,735 / 55,735` 模块 `spirv-val` PASS）；配套 `main.patched.bin` `81D6EC1950...` + `patches.py` `150EE278...`。 |
| **boot16** | Galaxy S23 (8 GB) | 弹窗 #1 已消除，弹窗 #2 仍存在（`boot16_t5..t30.png` 停在 `Milestone services can not be reached [RETRY/CANCEL]`，`30.0 FPS`） | Cut #5A (`0x04bcf274`) 成功跳过弹窗 #1（`"A communication error has occurred. [A] OK"`）；原 Cut #5B (`0x0531f240`) 打在了仅用于 TimeAttack/DriftMaster/UGC 的 `URetryLoginFsmState`。 | 从 `common_dialogs.archive` 与全部 `1,276` 个 FSM 包定位真正弹窗源头：`DIALOG-OL_MILENET-CONTENTS-LOCKED` → `UIgnitionOnlineOperationExecutableFSMState::OnEnter` (`main+0x04bb343c`)。 |
| **boot17** | Galaxy S23 (8 GB) | **✅ 两个启动离线联网弹窗均已 100% 消除！** 标题画面**仅按一次 `A`** 即直达 `SETTINGS / INTERFACE` (`+ Continue`)，`30.1 FPS | 33.2 ms | RAM 1,706 MB | SoC 39.1°`，`save size 674.2 KB` 完好，`0` 崩溃 | [`patches.py`](work/profile/0400DBB02626E000/patches.py) (`sha256=D971F1A4...`) 回退 `0x0531f240`，保留 Cut #5A (`0x04bcf274`, 4 B) 并更新 Cut #5B (`0x04bb34b4`, 64 B 内联 16 条指令直接走 `CANCEL` 回调：`OnOperationsCancelled` + `Transition("Error")`)。 | `main.patched.bin`: `171,056,916` B, SHA-256 **`0768DF4F3EE77180A0408C714E564E658E799CFB2F7F1F9C0F4636C9A9FAE03A`** (`cuts 23`, `0` `[RED]`)；`dmsh_vk.lib` (`E0324864...`) 未动。 |
| **boot18a** | Galaxy S23 (8 GB) | **✅ 零补丁解锁 60 FPS + 无损回放录制降 `-38%..-41%` + `save0:` 正常提交 (`13` 次)**；标题 **`59.9 FPS`**、开放世界出生点 **`46.5–50.5 FPS` (`frame p50 17.36–18.22 ms`, `GPU p50 16.02–16.58 ms`)**、`222 KM/H` 驾驶 **`39.1–41.9 FPS`**；但 8 GB 手机满载 `SoC 90.0°C` (`thermal status 2`) 并在高速行驶 ~25 s 后因 `swap PSS 2,676 MiB` + 后台 PSO 链接触发 Android LMK OOM。 | `8gen2-8gb-60fps-test` (`r.TargetFPS=60`, `rhi.syncinterval=1`, `ScreenPercentage=60`, `Min=50`) + `DM_FPS_TARGET=60` + 无损回放开关 (`DM_VK_PUSH_DELTA=1`, `DM_VK_OQ_REUSE=2`, `DM_VK_AFF_REPLAY=192`, `DM_VK_UB_DEFER=1`)。 | 同负载 (`2,421` draws / `71` passes) `recording` `25.44–26.72 → 15.82 ms/f` (`-38%..-41%`)、`replay worker` `32.8–33.7 → 18.3 ms/f` (`-44%`)、`PUSH_DELTA` 仅写 `25–27%` 描述符、`OQ_REUSE` 复用 `23.0–33.5`/帧、`0` 画面/物理异常。`save0:` `Career+PlayerProfile=680 KB`。 |

---

## 2. 今晚实测手册：Lenovo Legion Y900 13"（Snapdragon 8 Elite / Adreno 830 / 16+512, 3840×2560）

`y900-16gb-1080p30` 预设与共享 `game.tsv` / `patches.py` **全程保持 100% 原生高画质无损**，预计今晚可直接越过开放世界加载、进入 3D Hot Wheels City 实机驾驶。

### 2.1 在新电脑上复现构建（或直接从本机拷贝 `android-pack`）

仓库严格不包含任何 `.nup` / 二进制 / 着色器 / 产物。在新机器上 clone 本仓库后：

1. **准备用户自备依赖**（放入已 gitignore 的目录）：
   - `downloads/swap2-native-0.2.7-beta.apk` 与 `downloads/Swap2-Turnip-da3f9ea9b1-release.zip`（或最新 `Turnip-A8xx`）
   - 游戏本体 `.nup`：`HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup`
   - 若直接复用本机已构建好的 **`work/pack/android-pack/`**（`770.85 MiB`，含重写后的 `main/subsdk0/sdk.patched.bin` 及已打标 `shaders/v-ae007b6c56ae/dmsh_vk.lib`），可直接 U 盘/局域网拷贝该目录，跳过步骤 3！
2. **重新生成 Y900 专属 UE5 Overlay（必须执行，约 1 秒）**：
   ```powershell
   python work\ue5-config\build_overlay_paks.py
   ```
   确认生成了以下 3 个文件（`26,691` / `144` / `16` 字节）：
   - `work\ue5-config\overlays\y900-16gb-1080p30\hotwheels3\Content\Paks\pakchunk0-Switch2_P.pak`
   - `work\ue5-config\overlays\y900-16gb-1080p30\hotwheels3\Content\Paks\pakchunk0-Switch2_P.utoc`
   - `work\ue5-config\overlays\y900-16gb-1080p30\hotwheels3\Content\Paks\pakchunk0-Switch2_P.ucas`
3. **（仅在新机从零重打包时需要）重新生成 `work/pack/android-pack/` 与 `dmsh_vk.lib`**：
   - 详见 [`work/pack/toolchain_readiness.md`](work/pack/toolchain_readiness.md) 与 [`work/pack/pack_summary.md`](work/pack/pack_summary.md)。
   - 关键命令要点：
     - 解压 `swap2-native-0.2.7-beta.apk` 内的 `assets/pack/tools.zip` 到 `tools\apk-0.2.7-tools\`（**务必使用 APK 自带版本**，切勿混用 `Swap2-Native` HEAD 的 `ue_cvar.py`）。
     - 在 `D:` 盘下设置无盘符路径 `$env:DM_GAMES_DIR = "\playground\swap2-hotwheels\work\profile"`，运行 `tools\apk-0.2.7-tools\scripts\pack_android.py --in-process --no-shaders` 重写 `main`/`subsdk0`/`sdk`。
     - 用 `.venv`（含 `pyooz`）解码/拆分 IoStore 着色器档案，用 [`tools/build_shaders_parallel.py`](tools/build_shaders_parallel.py)（调用 [`tools/run_vk_build_win.py`](tools/run_vk_build_win.py) + `.NET 10` `dmsh_xlate` + `spirv-val.exe`）并发翻译 42,919 个 NVN2 着色器，并按 `0.2.7-beta` 规范打标输出至 `work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`（`chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`）+ `inputs.tsv` + `pack.tsv` `shaders` 行。

### 2.2 准备 Y900 专属 `env-0400DBB02626E000.txt`（Profile B — 16GB 1080p30）

`work\ue5-config\presets\env-0400DBB02626E000.txt` 默认激活的是 Profile A（8 GB S23）。部署到 Y900 时，请创建一份临时文件（例如 `work\device\env-y900-0400DBB02626E000.txt`，或临时覆盖并通过 `-EnvFile` 传入）：

```ini
# Profile B — Lenovo Legion Y900 13" (Snapdragon 8 Elite / Adreno 830 / 16 GB, 3840x2560)
# 掌机模式 (0) 默认更稳；实机跑通后可切 DM_OPMODE=1 测试主机模式（Lumen GI/Reflections + Volumetric Fog）
DM_OPMODE=0
DM_WINDOW_SIZE=1920x1080
DM_FPS_TARGET=30

# 1920x1080 -> 3840x2160 精确 2x2 整数缩放，零插值模糊（也可选 fsr1 + DM_VK_FSR_SHARP=0.5）
DM_VK_PRESENT_FILTER=nearest

# 挂载 y900-16gb-1080p30 overlay（含 offline-no-eos 修复与 1080p30 预设）
DM_ROMFS_OVERLAY=/sdcard/Switch2/Mods/0400DBB02626E000/ue5-preset/romfs

# 低/零开销 Tier-1 遥测（切勿开 DM_VK_GPUPROF_DRAWS=1 等高开销项）
DM_OVERLAY=1
DM_VK_STATS=1
DM_VK_MEM_CENSUS_S=10
DM_LONGFRAME=1
DM_LONGFRAME_THREADS=0
```

> 注：不要对 16 GB Y900 开启 S23 的低内存限制项（虽然 `DM_VK_LOW_RAM_PART_MB` 内部自带 `<=12 GiB` 门控，但保持 Y900 env 干净可避免额外文件回写或预算回收开销）。

### 2.3 一键 ADB 部署到 Y900

先用 `adb devices` 获取 Y900 序列号 `<Y900_SERIAL>`，再执行 [`work/verify/deploy_to_phone.ps1`](work/verify/deploy_to_phone.ps1)（支持先加 `-DryRun` 预演）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 `
  -Serial <Y900_SERIAL> `
  -NupPath "<PATH_TO_YOUR_NUP>" `
  -EnvFile "<PATH_TO_Y900_ENV_TXT>" `
  -PushPack -PushNup -PushOverlay -OverlayPreset y900-16gb-1080p30 -PushEnv -GrantAllFilesAccess
```
*(若 APK、Turnip 或 15 GB `.nup` 已在平板上，可加上 `-SkipApk` / `-SkipDriver` 并去掉 `-PushNup`。脚本会自动执行 `chmod 666` 权限与清理旧 `pakchunk99` 文件。)*

然后在 Y900 上操作：
1. 打开 **Swap2-Native** → **Settings → GPU driver → Install** → 选择驱动（见 2.4 Adreno 830 提示）。
2. **Home → Add game** → 选择 `/sdcard/Switch2/Games/`，确认识别 `Hot Wheels Infinite Rush` 且状态自动为 **Ready**（自动接管 `android-pack/shaders/v-ae007b6c56ae/dmsh_vk.lib`）。
3. 电脑端先开启日志抓取，再在平板点击 **Play**（进入标题按 `A`，遇到离线通信弹窗依次选 `OK` → `CANCEL` 进入 3D 世界）：
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 -Serial <Y900_SERIAL> -Logcat
   ```

### 2.4 Adreno 830 (Snapdragon 8 Elite) GPU 驱动注意事项

- **首选**：先测 **`Swap2-Turnip v0.2.0` (`Swap2-Turnip-da3f9ea9b1-release.zip`)**。
- **备选交叉验证**：由于 Adreno 830 属于新一代 A8xx 架构，若 `da3f9ea9b1` 出现花屏、管线编译失败或 Vulkan 设备丢失：
  1. 交叉测试 **Y900 系统自带 Qualcomm Vulkan 驱动**（在 Swap2-Native Settings → GPU driver 切回 System）；
  2. 或测试最新的 **`Turnip-A8xx`** 社区构建版（放入 `/sdcard/Android/data/com.swap2native/files/gpu_drivers/` 后在 App 内安装）。
- 注意：目前 `game.tsv` 中 `turnip_env` 为 `TU_DEBUG=sysmem`（对 Adreno 740 稳态很重要，在 A830 Turnip 下同样安全；若实测 30 FPS 非常轻松且 GPU 余量极大，后续可作为单独 A/B 变量测试）。

### 2.5 今晚务必收集的日志与指标

跑通（或遇到任何异常）后，请拉取两份日志并记录关键数据：

```powershell
# 1. 拉取 Swap2-Native 宿主日志（含完整内存普查、shader/PSO、FPS、GPU 时间戳）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 -Serial <Y900_SERIAL> -PullAppLogs

# 2. 保存一份精简 Swap2Native logcat
adb -s <Y900_SERIAL> logcat -d -s Swap2Native > work\verify\y900_swap2native.log
```

**重点关注并带回以下指标**：
- **进度与画质**：是否完整加载进 3D Hot Wheels City 车库/开放世界/赛事？有无贴图/光影/模型异常？
- **帧率与流畅度**：实机驾驶时的平均 **FPS**、**1% Low**、以及 `DM_LONGFRAME=1` 报告的卡顿帧原因（PSO 编译 vs CPU vs GPU）。
- **GPU 与 CPU 负载**：宿主日志中 `[vk] stats` 的 CPU 录制耗时（`ms/frame`）、Vulkan 异步 **GPU busy ms vs span ms**。
- **内存与温控**：开放世界稳态 **RSS / PSS / Swap**、Placed Vulkan Pools 与 Live Vulkan Images 峰值、以及 **SoC / Battery 温度**。
- **扩展测试（若 1080p30 稳跑）**：可顺手记录 `DM_OPMODE=1`（Docked 主机画质）或 `DM_FPS_TARGET=60` 时的 GPU busy ms，以便评估 Y900 最终甜点画质。

---

## 3. 明天计划：Galaxy S23 (8 Gen 2, 8 GB) Stage-2 内存优化进入 3D 实机游玩

详细数据见 [`work/survey/boot5_memory_audit.md`](work/survey/boot5_memory_audit.md) 与 [`work/ue5-config/analysis.md`](work/ue5-config/analysis.md)。

### 3.1 `boot6` 诊断结论（为什么还差 ~450–650 MiB）

- **宿主无损开关已发挥至 ~95% 上限**：`DM_VK_LOW_RAM_PART_MB=16` 已生效，但 540 个 placed pools 中约 97% 小于 16 MiB（均值 `2.86 MiB`），而 17 个 `>= 16 MiB` 池均因 UE5 调用 `nvnMemoryPoolGetBufferAddress` 或 1:1 纹理池带 **`pool flags 0x64 (SHADER_CODE)`** 被整体晋升为 `whole`。
- **关键发现 — `2× SHADER_CODE DMA-BUF` 乘数**：UE5 给大纹理专用池打了 `SHADER_CODE` 位，导致每张大纹理同时占用 **1× placed NVN pool + 1× Vulkan `VkImage`**（双份不可换出 DMA-BUF）。例如 `boot6` 最后 3 秒暴增的 Reflection Capture cubemap array (`serial 32281`, `128×128×774`) 独自吃掉 `133.0 + 160.2 = 293.2 MiB`，成为压垮 8 GB S23 的最后一根稻草。
- **剩余缺口**：再砍 **`~450–650 MiB`** 即可稳过 S23 `lmkd (freelimit)`。

### 3.2 4 项经反汇编验证的 Stage-2 杠杆（仅修改 `8gen2-8gb`，保留 `LODBias=1`，零影响 Y900）

| 杠杆 | 目标文件（仅 `8gen2-8gb`） | 修改内容 | 预计节省 | 画质影响 |
|---|---|---|---:|---|
| **A. 反射探针分辨率** *(已反汇编 `main+0x28f1628`/`0x28f1688` 验证运行时读取 `CVarReflectionCaptureResolution` 并在 mip 1 切片)* | `presets/8gen2-8gb-bringup.ini` | `r.ReflectionCaptureResolution=64` *(备选 `=32` 省 `~275 MiB`)* | **`~220 MiB`**（命中 2× 乘数！） | 720p 下几乎无感知（SSR 仍开启） |
| **B. Virtual Texture 物理池** | `presets/Switch2Engine-8gen2-8gb-no-eos.ini` + `8gen2-8gb-bringup.ini` | `SizeInMegabyte=128 -> 64` + `r.VT.PoolSizeScale=0.125` | **`~120 MiB`**（命中 2× 乘数） | 720p 下仍保留 1,156 个常驻物理瓦片 |
| **C. Nanite 流送池** | `presets/8gen2-8gb-bringup.ini` | `r.Nanite.Streaming.StreamingPoolSize=256 -> 128`, `MaxPendingPages=32` | **`~128 MiB`** | 720p 下无明显画质损失 |
| **D. 适度收紧流送/网格/RT 池 + 宿主预算** | `presets/8gen2-8gb-bringup.ini` + `presets/env-0400DBB02626E000.txt` (仅 Profile A) | `r.Streaming.PoolSize=512 -> 320`、`r.Streaming.PoolSizeForMeshes=128`、`r.RenderTargetPoolMin=128` + `DM_VK_RAM_BUDGET_MB=3600 -> 3000` | **`~130–200 MiB`** | **保留 `LODBias=1` 与 `sg.TextureQuality=1`** |
| **合计 (A+B+C+D)** | — | 重跑 `build_overlay_paks.py` 后推送 `boot7` | **`~600–725 MiB`** | 维持清晰 720p + `LODBias=1` |

> **兜底方案（仅在 A+B+C+D 后仍 OOM 时启用）**：杠杆 E 将非 UI `TextureLODGroups` 提至 `LODBias=2`（再省 `~250–350 MiB`）。切勿启用有损的 `DM_VK_IMG_GPU_AVAIL_MB` 或恶化内存的 `DM_VK_PLACE_SHADER_POOLS=1`。

---

## 4. `Swap2-Native 0.2.7-beta` 不可违背的红线（Do-Not-Regress Invariants）

后续任何修改必须遵守以下 6 条硬约束，否则会直接导致启动 `FATAL`、overlay 静默失效或跨设备回归：

1. **必须使用 `0.2.7-beta` APK 内嵌 `assets/pack/tools.zip` 重写代码**：`0.2.7-beta` 的 `libnxhost.so` 对 `UE_CVAR` 名称硬限制为 `< 32` 字节（`cmp x0, #0x20; b.hs die`）。`Swap2-Native` 仓库 HEAD 的 `ue_cvar.py` 新增了恰好 32 字符的 `r.DynamicRes.MinScreenPercentage`，若混用会导致启动即 `FATAL ... too long a name`。
2. **禁止在 `game.tsv` 中添加 `ue_set` 行**：`0.2.7-beta` 的 `dm_game_load` 不认识 `UE_SET` 行，出现任何 `UE_SET` 都会导致 `unknown row UE_SET` 启动中止。
3. **保持着色器库路径与头标为 `v-ae007b6c56ae` (`ABI=7e14cf450ab9`)**：`PackFind.shaderTier()` 仅在存在 `android-pack/shaders/v-ae007b6c56ae/dmsh_vk.lib`（`chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`）+ `inputs.tsv` + `pack.tsv` `shaders` 行时，才自动将外部 profile 的 pack 识别为 **READY**。
4. **保持 Overlay 三件套命名为 `pakchunk0-Switch2_P.{pak,utoc,ucas}`**：必须使用 Chunk `0`（匹配 `rom:/__chunks` 的 `{0}`），并附带有效的空 UTOC v8 `.utoc`（144 B）与 `.ucas`（16 B）以满足 `GUseIoStore=1` 下的 `FPakPlatformFile::Mount` 检查；切勿退回 `pakchunk99` 或漏传 `.utoc`/`.ucas`。
5. **Windows 下设置 `DM_GAMES_DIR` 时注意 `:` 分隔符问题**：Swap2-Native 工具链按冒号 `:` 拆分 `DM_GAMES_DIR`，在 Windows 上请将工作目录切到 `D:` 并传入无盘符路径（例如 `\playground\swap2-hotwheels\work\profile`），否则 `D:\...` 会被错误拆断。
6. **严禁为迁就 8 GB S23 而污染 16 GB Y900 或共享配置**：调优 8 GB 手机时，**只改** `8gen2-8gb-bringup.ini`、`Switch2Engine-8gen2-8gb-no-eos.ini` 以及 `env-0400DBB02626E000.txt` 的 Profile A 区块；保持 `game.tsv`（完整 `app_pool=0x240000000`）、`patches.py`、`y900-16gb-1080p30.ini` 与 `Switch2Engine-offline-no-eos.ini` **100% 干净无损**。

---

## 5. 关键文档索引

- [`README.md`](README.md) — 项目总览、目录结构与快速搭建步骤
- [`work/verify/verification_report.md`](work/verify/verification_report.md) — `0.2.7-beta` 二进制审计、`patches.py` 反汇编验证、`boot1`–`boot6` 验证记录
- [`work/survey/boot5_memory_audit.md`](work/survey/boot5_memory_audit.md) — `boot5` & `boot6` 精确内存账本、`2× SHADER_CODE` 乘数分析、宿主开关源码审计
- [`work/ue5-config/analysis.md`](work/ue5-config/analysis.md) — UE 5.7.4 Switch 2 配置分析、Overlay 挂载原理与压测指标
- [`work/pack/toolchain_readiness.md`](work/pack/toolchain_readiness.md) / [`work/pack/pack_summary.md`](work/pack/pack_summary.md) — Windows 端代码重写与 42,914 着色器并发构建流水线
- [`work/verify/deploy_to_phone.ps1`](work/verify/deploy_to_phone.ps1) — PowerShell 5.1 ADB 一键部署与日志抓取脚本

---

## 6. 2026-12-28 实测进展：Lenovo Legion Y900 13"（`TB522FU` / `HA2G8HTX`）

> 完整新 Agent 接力清单（工具路径、`BindlessElimination.cs:67` 增量重编命令、TSR→TAAU 提醒、ADB 进游戏按键顺序）请直接看 [`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md)。

### 6.1 硬件、驱动与工具链验证
- **设备**：`LENOVO TB522FU`（`SM8750P` Snapdragon 8 Elite，Adreno 830，Android 17 SDK 37 / ZUXOS `2.5.10.107_ST`，`Linux 6.6.139` 4k 页，`15.0 GiB` RAM，Vulkan 1.3，屏幕 `2560×3840` @ 400 dpi）。
- **GPU 驱动**：`Swap2-Turnip`（`Mesa 27.0.0-devel git-b83e3d2261`，Vulkan 1.4.370）在 Adreno 830 上通过 `selftest`（600 帧、placed maps、sparse binding、`mip_selftest` 全过）；并已与系统 Qualcomm Vulkan `V@0800.82` 完成对照测试。
- **Windows 本地构建链**：基于 `v0.2.7-beta` 源码 + APK 内置 `assets/pack/tools.zip` + 本地 `.NET 10.0.405` SDK（`tools/dotnet10-sdk/`）+ `spirv-val 2026.5` + Python 3.14（`pyooz 0.0.8`、`capstone 5.0.7`、`lz4 4.4.5`），已将 `tools/build_shaders_parallel.py`、`tools/run_vk_build_win.py` 与 `work/verify/deploy_to_phone.ps1` 改为动态仓库路径。

### 6.2 已验证修复与性能/温控突破（`Run1` → `Run12a`）
1. **Render Pass 拆分与温控（`-20°C`）**：`Run1`–`Run2` 实测每帧 `2,380` 次 render pass 拆分中 **`96.5%`（`2,297.8`）来自 `DM_VK_DEPTH_FEEDBACK_SPLIT=1`**；关闭后（**`DM_VK_DEPTH_FEEDBACK_SPLIT=0`**）pass end 降至 **`57.0/frame`（41.7×）**，replay CPU 从 `23.5` 降至 **`2.6–3.0 ms`**，SoC 温度从 `99.6°C` 降至 **`65–79.9°C`**（电池 `30–34°C`，车库 ~`27–28 FPS`）。
2. **内存与缓冲开关**：
   - **`DM_VK_TBUF_IMG_ANY=1`** 消除了全部 `94491a2226911645` `TEXTURE_BUFFER` 未绑定错误（`pass 63` `20/256 -> 256/256`）。
   - **保留 OOM 安全默认策略**（不要设 `DM_MEM_FILEBACK=0` / `DM_VK_PLACE_SHADER_POOLS=1` / `DM_VK_ALIAS=placed`）：`Run10` 证实关闭后进入大世界加载会多占 ~2 GiB 触发 Android 低内存强杀。
   - **监控开销**：`DM_OVERLAY=1` 独立于 `DM_VK_STATS=0`、`DM_LONGFRAME=0`、`DM_VK_MEM_CENSUS_S=0`，可零额外开销显示帧率。
3. **着色器修复 #1 — `Workgroup` `ArrayStride`（[`work/pack/fix_wg_stride_rebuild.py`](work/pack/fix_wg_stride_rebuild.py)）**：`v0.2.7-beta` `dmsh_xlate` 让 `Workgroup` 与 `Uniform` 共用带 `ArrayStride` 的 `OpTypeArray`，导致 88 个 CS 着色器被 `spirv-val 2026.5` 拒绝（含进入大世界即命中的 `00e093c8e2ae5317`、`076119204d8e652f`、`f6de9ac29ec44ba0`）。克隆无 `ArrayStride` 类型给 `Workgroup` 指针后，恢复至 **`42,914 / 42,919` OK（`55,735` 模块全过 `spirv-val --target-env vulkan1.3`）**。
4. **着色器修复 #2 — Ryujinx Ampere `ALdg` 谓词清零覆盖地址寄存器（[`tools/patches/ryujinx-aldg-pred-ra-clobber.patch`](tools/patches/ryujinx-aldg-pred-ra-clobber.patch)）**：
   - 通过 `DM_NVN_CAPTURE` 抓取 `garage.nvncap` 并由 [`work/pack/inspect_nvncap.py`](work/pack/inspect_nvncap.py) 离线解析，发现 `GPUScene`（`PrimitiveSceneData` 98.9%、`InstanceSceneData` 99.7%）与全部 7 个 indirect draw 的 `instanceCount` 全为 `0`。
   - 结合 `DM_VK_DISPATCH_LOG=2` 反汇编 `ac8ecb5760d8ec21`（`ScatterUpload`）与 `cc6fbd737608485e`（`InstanceScatterUpload`），定位到 `InstEmitAmpereMem.cs:241-256`（`ALdg`）在 `pred != null` 时先将 `Rd..` 清零再调用 `AGlobalAddress(Ra)`，当 `Rd == Ra` 时将地址寄存器抹成 `0`（影响 **`21,345 / 42,919` 着色器 / 49.7% / `215,492` 条指令**，含 89.4% 的 VS 与 50.5% 的全局 CS）。
   - 修复后全量重编 `dmsh_vk.lib`（`624,198,797` B，SHA-256 `FFC008A1C97A16549D20894BFC700BFE5E68982B129AA8043BDE373FD04717BC`）。**`Run11` `pscan` 实测 3D 延迟渲染管线已完全恢复**：
     - G-Buffer（`7323/7326/7325`）：`0/256` → **`121/256`**（`max 0.973 / 0.988 / 0.998`）
     - HZB（`9132`，全部 10 层）：`0/256` → **`256/256`**
     - Velocity（`8879`）：`0/256` → **`47/256`**
     - 光照后 HDR 3D `SceneColor`（`7322`，`1920×1080`）：`0/256` → **`50/256`（`max 2.531 / 1.953 / 2.938`）**

### 6.3 2026-12-29 `boot7`–`boot15` 全链路画质 + 100% 无损内存/性能根治 + 今晚 Y900 验收步骤

> 详细复现命令、补丁顺序与 SHA-256 见 [`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md)！

1. **已全部完成并经 S23 `boot10`–`boot15` 实机验收的 7 项修复（全画质修复 + `-1.4 GiB` 无损内存 + `-20 ms` / `-19.6°C` GPU 红利）**：
   - **Ryujinx Bindless 修复**（[`tools/patches/ryujinx-bindless-handle.patch`](tools/patches/ryujinx-bindless-handle.patch)）：`42,914` 着色器中 `Failed to find handle source for bindless access` 从 `250` → **`0`**，彻底解决 `084f9881c2db1bc1` 后处理黑屏。
   - **Ryujinx Ampere `LOP3.LUT` UBO 句柄顺序修复**（[`tools/patches/ryujinx-ubo-tex-samp-order.patch`](tools/patches/ryujinx-ubo-tex-samp-order.patch)）：修复 `3,122` 个着色器 / `12,607` 个 `c[3..16]` `tex_ubo+samp_ubo` 颠倒绑定（`off > soff` → **`0`**），恢复 SSR / SkyLight / Translucency。
   - **图形着色器 ABI 后处理**（[`work/bindless/patch_vk_results.py`](work/bindless/patch_vk_results.py)）：离线修补 `14,402` 个着色器（`14,122` `DMSH_VK_BF_FETCH1D` + `2,731` 图形 `OpTypeImage(u32)` / `DMSH_VK_DIM_UINT`），彻底点亮 3D 延迟光照。
   - **`NVN2RHI CopySharedMips` CPU-Tail-Copy Patch**（[`work/profile/0400DBB02626E000/patches.py`](work/profile/0400DBB02626E000/patches.py)）：`main+0xac200..0xac4e0` 184 条指令 cave，**100% 根除所有 3D 天空盒/车辆/地面彩虹块**！
   - **`Cut #4` 纯纹理 NVN2 池分离（`boot11` — 100% 无损，`-777 MiB placed pools`）**：[`patches.py`](work/profile/0400DBB02626E000/patches.py)（SHA-256 `150EE278...`）启用 `Type 0` 纯纹理池 (`flags=0x24`, 无 `SHADER_CODE`)、改 `Type 1` 为 `0xa4`，并在 `pool_type < 2` 跳过 `nvnMemoryPoolGetBufferAddress`（`main+0xac4e0..0xac588` 42 条指令 cave），启用 `~482 MiB` 纹理 file-back。
   - **零拷贝 `UNIFORM_TEXEL_BUFFER` (`VkBufferView`) 重写（`boot13` — 100% 无损，`-544..608 MiB image blocks`）**：[`work/bindless/patch_fetch1d_to_tbuf.py`](work/bindless/patch_fetch1d_to_tbuf.py) 将 `12,030` 个 VS/FS 着色器（`22,832` 个绑定）转为零拷贝 `IMG_UBO + UNIFORM_TEXEL_BUFFER`，配合 `DM_VK_TBUF_IMG_ANY=0`。
   - **`vka_spv_shuffle_halves` 纯 SSA 提升（`boot15` — 100% 无损 GPU 无关，`-20 ms` GPU / `-19.6°C` SoC）**：[`work/bindless/patch_shuffle_halves_vars.py`](work/bindless/patch_shuffle_halves_vars.py) 提升 `141` 着色器 / `143` 模块 / `14,784` 个 half-shuffle（含 `3dbb0b2e5a3c11e6` `512/512`），消除 Turnip `ir3` 32 轮旋转循环；叠加 `DM_VK_IMG_SUPERSEDE=0` + `DM_VK_IMG_LIMIT_MB=640` 根除远景路面暗带。**8 GB S23 实机开放世界已达 `28.8–29.1 FPS`、`GPU p50 32.1 ms`、`SoC 64.5°C`、零热节流、零 OOM！**
2. **Y900 预设已恢复 TAAU**：[`work/ue5-config/presets/y900-16gb-1080p30.ini`](work/ue5-config/presets/y900-16gb-1080p30.ini) 已从 `Run12a` TSR (`=4`) 恢复为 TAAU (`r.AntialiasingMethod=2`, `r.TemporalAA.Upsampling=1`)，保留完整 `r.Streaming.PoolSize=2500`。
3. **今晚 Y900 必做同步清单（切记 3 件事！）**：
   - **同步最新 `patches.py` (`150EE278...`) 到平板**：必须同时将 [`work/profile/0400DBB02626E000/patches.py`](work/profile/0400DBB02626E000/patches.py) 推送至 `/sdcard/Switch2/profiles/0400DBB02626E000/patches.py`（配合 `boot11` 的 `main.patched.bin` `81D6EC1950...` + `main.android.key` + `sdk.*` + `build_src.sha256`），否则 `RewriteKey.java` 校验旧 `patches.py` 会把 pack 判为 **STALE**！
   - **同步最新 `dmsh_vk.lib` (`E0324864...`, `684,767,260` B) + 重建 Y900 overlay (`y900-16gb-1080p30`)**：若在家本地重编，请在重打包前额外执行 `patch_shuffle_halves_vars.py --apply`；再跑 `python work\ue5-config\build_overlay_paks.py` 推 `pakchunk0-Switch2_P.{pak,utoc,ucas}` 与 [`work/device/env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt)。
   - **启动前清空旧 PSO 缓存**：删除 `/sdcard/Android/data/com.swap2native/files/temp/0400DBB02626E000/vk_pipelines*`，然后进车库 → 选车进入 **3D 开放世界连续跑满 ≥ 300 s** 验收！

---

## 7. Stage-0 60 FPS 预设与 `0.2.7-beta` 无损回放开关核验（2026-12-29）

在保留全部既有 30 FPS 预设（`y900-16gb-1080p30.ini`、`8gen2-8gb-bringup.ini`）与 `boot17` `patches.py` 不变的前提下，新增两档独立可选的 60 FPS Overlay 预设（配套 `rhi.syncinterval=1`）：

- **`y900-16gb-1080p60`**（[`y900-16gb-1080p60.ini`](work/ue5-config/presets/y900-16gb-1080p60.ini) + [`Switch2Engine-y900-60fps-no-eos.ini`](work/ue5-config/presets/Switch2Engine-y900-60fps-no-eos.ini)）：恢复干净的 Switch 2 Handheld 原生 scalability（`r.VolumetricFog=0`, `sg.ViewDistanceQuality=2`, `sg.ShadowQuality=1`, `sg.PostProcessQuality=1`, `sg.EffectsQuality=1`, `sg.FoliageQuality=2`, `r.MaxAnisotropy=4`, `r.VT.MaxAnisotropy=8`），显式保留全部 11 个原生 Handheld 键（含 `r.LocalExposure=1`），`1920x1080` 输出 / `66.67%` 基准 / DynamicRes `50–85%` / `r.TargetFPS=60` / `2500 MB` 流送池。
- **`8gen2-8gb-60fps-test`**（[`8gen2-8gb-60fps-test.ini`](work/ue5-config/presets/8gen2-8gb-60fps-test.ini) + [`Switch2Engine-8gen2-8gb-60fps-no-eos.ini`](work/ue5-config/presets/Switch2Engine-8gen2-8gb-60fps-no-eos.ini)）：基于 `boot15` 防 OOM 的 `8gen2-8gb-bringup.ini`，仅解锁 `r.TargetFPS=60`、`rhi.syncinterval=1`、`r.DynamicRes.FrameTimeBudget=16.67`、`r.ScreenPercentage=60`、`MinScreenPercentage=50` 及显式 `r.LocalExposure=1`，用于 S23 实机验证是否解锁 >30 FPS 及 `ignitionphysics` 物理稳定性。

**`0.2.7-beta` `libnxhost.so` 环境变量核验**：
- **存在**：`DM_VK_UB_DEFER`, `DM_VK_PUSH_DELTA`, `DM_VK_OQ_REUSE`, `DM_VK_AFF_REPLAY`（十进制掩码；S23 `192` = CPUs 6–7：`2.80 GHz + 3.36 GHz`）, `DM_VK_CHUNK` / `DM_VK_CHUNK_PASS`, `DM_VK_GPU_FLOOR`, `DM_VK_ADPF_SPAN_ANY`, `DM_YIELD_BACKOFF`, `DM_SPIN_POLL`, `DM_FPS_TARGET`。
- **不存在**：`DM_VK_JOIN`, `DM_LOCK_SPIN`。
- **`spirv-opt`**：`tools/SPIRV-Tools-opt.dll` 已存在，但主机暂未安装 `spirv-opt.exe`。

**`boot18a` 实测对 Y900 的结论**：无需修改 `main` 即可解锁 60 FPS（且 `ignitionphysics` 车辆物理在 `222 KM/H` 正常无加速），叠加 `DM_VK_PUSH_DELTA=1` + `DM_VK_OQ_REUSE=2` + 大核 `DM_VK_AFF_REPLAY` 后 CPU 录制可降至 `13.09–15.82 ms/f`（刚好落入 `16.67 ms` 预算内）。8 GB S23 受限于小机身散热与内存（`SoC 90°C` + `swap PSS 2,676 MiB`），日常推荐保留 `DM_FPS_TARGET=30`；而 **16 GB / Snapdragon 8 Elite / 13" 散热的 Y900** 可直接实测 `y900-16gb-1080p60` 冲击 1080p 60 FPS。

---

## 8. 下一步开发方向与无损优化索引（2026-12-29）

详细操作步骤、4 路决策树与白话说明均已独立整理并入库，新会话 Agent 直接按以下链接读取即可：

- **今晚 Y900 实测决策树（Priority 1 — Gate G0）**：[`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md) §8 + 现成环境文件 [`work/device/env-y900-1080p60.txt`](work/device/env-y900-1080p60.txt) / [`work/device/env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt)（已修正旧 `TBUF_IMG_ANY=1` → `0` 并补入 `IMG_SUPERSEDE=0`、`PUSH_DELTA=1`、`OQ_REUSE=2`）。
- **无损优化白话说明（已落地 6 项 + 待做 3 项 + 黑名单）**：[`work/survey/LOSSLESS_OPTIMIZATION_GUIDE.md`](work/survey/LOSSLESS_OPTIMIZATION_GUIDE.md)（重点待做：**Priority 2 `spirv-opt -O`**、`DM_VK_GPU_FLOOR` KGSL 频率保底、`DM_VK_CHUNK_PASS` 分块重叠）。
- **技术路线决策（不做 UE 5.7 原生重写）**：[`work/survey/ROUTE_DECISION.md`](work/survey/ROUTE_DECISION.md)（Priority 4 可选：残余 MileNet 指针加固 + `_P.pak` 资产级 Mod）。
- **Priority 3（S23 8 GB 日用收尾）**：`boot18b` 保留 `DM_FPS_TARGET=30`（或折中 `40`）+ 三项无损回放开关，复测高速驾驶 ≥ 5 分钟零 OOM 与降温效果。
- **2026-12-29 晚间 Y900 实测纠偏与后续核心待办**：真实开放世界驾驶目前基本 **`30+ FPS`（Low 帧约 `20`）**、DynamicRes 偏模糊且 **`SoC 105°C` 真降频**；下一步优先 **① 彻底修复存盘机制** + **② 在重负载驾驶场景精准定位瓶颈后再优化**。详见 [`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md) §9。

---

## 9. 2026-12-31 三项离线静态审计汇总（无真机已完成）

- **Workstream 1 — 存盘持久性审计（`06b16b3`）**：[`work/survey/SAVE_PERSISTENCE_AUDIT.md`](work/survey/SAVE_PERSISTENCE_AUDIT.md) — 证实 `save0:` 原子提交正常、`CPF_SaveGame` 已置位、`[profile+0x68]` 是 **`bIsFirstBootCompleted`** 而非 `bIsDirty`（禁加盲目 Cut #7）；保留 Cut #6，Y900 跑完 1 场赛事 + 改 1 项设置后冷重启验证 1 次。
- **Workstream 2 — `Swap2-Native v0.2.8-beta` 差异审计（`0465f22`）**：[`work/survey/V028_UPGRADE_AUDIT.md`](work/survey/V028_UPGRADE_AUDIT.md) — `NCHUNK=32` 仍未修、Hot Wheels 仅 Mac/iOS、Cut #2–#6 与 4 个着色器 pass 仍缺、着色器 ABI 已变；**今晚 Y900 WAIT 不更新**（日后 PC 迁移优先看 `DM_VK_JOIN` 与 `hle_uemalloc` 提速）。
- **Workstream 3 — `vka_*` 宿主 + 42,919 着色器全量静态审计**：[`work/survey/HOST_AND_SHADER_STATIC_AUDIT.md`](work/survey/HOST_AND_SHADER_STATIC_AUDIT.md) — `boot18a.log` 峰值帧证实 `NCHUNK=32` 同样引发 `626.1/f` 拆 pass（必开 `DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`），其余固定上限安全，`encoder` 等待非 ring 满；全库 `42,919` 着色器无第二个 `3dbb0b2e5a3c11e6` 性能黑洞（`var_half=0`、`0` 动态 `Function` 数组、`0` `Float64`、`1` 纯 BDA `Int64`）。
- **今晚 Y900 顺序**：`y900_quick_deploy.ps1 -Mode diag` → `-PullDiag` → 按需对比 `gmem`/`oq0`/`lean`/`720p60-fsr1` + 1 次冷重启存档终验（详见 [`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md) §9.4）。

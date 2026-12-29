# 无损优化白话说明与实操参考（`0400DBB02626E000`）

> 面向：开发者 / 玩家本人，以及今晚负责 **Lenovo Legion Y900 13"（Snapdragon 8 Elite / Adreno 830 / 16 GB）** 实测的 Agent。
> 目的：用大白话讲清 **什么是“无损优化”**、**已经做了哪些**、**还能再做哪些**、**哪些开关千万别踩坑**。

---

## 1. 一句话分清：“无损优化” vs “有损/画质权衡”

- **无损优化**：屏幕上的分辨率、贴图清晰度、光影、视距、特效 **和原版一模一样**；我们砍掉的只是翻译层、内存布局、驱动调度、未精简着色器里的 **“白费力气”**（例如：重复拷贴图、多余的 GPU 同步、驱动瞎降频、代码没化简导致 GPU 空转循环）。
  - *特点*：安全、可全局开启、同时惠及 **16 GB Y900** 和 **8 GB S23**。
- **有损 / 画质权衡**：调低内部分辨率（`ScreenPercentage` / DynamicRes）、降低贴图精度（`LODBias`）、关闭体积雾 / 动态模糊 / 降低视距等。
  - *特点*：严格放进独立可选的 `_P.pak` 预设档位里（`y900-16gb-1080p30` 高画质 ↔ `y900-16gb-1080p60` 掌机原生高帧 ↔ `8gen2-8gb` 低内存防 OOM），**绝不写死在共享补丁或着色器库里**。

---

## 2. 已经落地并实机验证的 6 项无损优化

| # | 优化项 | 大白话原理（砍掉了什么“白费力气”） | 实测收益 | 对应脚本 / 开关 |
|---|---|---|---|---|
| **1** | **减少 Render Pass 无谓拆分** | 原先每帧因为“深度反馈检查”把渲染通道硬拆 **2,380 次**，GPU 反复开关渲染目标、CPU 忙得团团转；关掉后恢复正常 **57 次/帧**。 | Pass 结束 **降 41.7×**，replay CPU **降 8×**（`23.5 → 2.6–3.0 ms`），SoC 降温 **`-20°C`** | `DM_VK_DEPTH_FEEDBACK_SPLIT=0` |
| **2** | **纯纹理 NVN2 池分离（`Cut #4`）** | 原版 UE5 给所有纯贴图池误打了 `SHADER_CODE` 标签，并无脑获取 GPU 缓冲地址；导致宿主把每张贴图锁进**不可换出、不可落盘的 DMA-BUF 显存**（双倍占用）。分离后纯贴图走普通池。 | `boot11`：`placed pools` **`-777 MiB`**（`1,547 → 762–784 MiB`），解锁 **`~482 MiB`** 纹理 file-back | [`work/profile/0400DBB02626E000/patches.py`](../profile/0400DBB02626E000/patches.py)（生成器 [`build_pure_tex_pool_patch.py`](../bindless/build_pure_tex_pool_patch.py)） |
| **3** | **零拷贝 `UNIFORM_TEXEL_BUFFER`** | 原先 `BF_FETCH1D` 1D 缓冲纹理被翻译层复制成一张张 `16384×H` 的 2D `VkImage`（白占几百 MB 显存）；离线改写 `12,030` 个 VS/FS 着色器为直接用 `VkBufferView` 原地读取。 | `boot13`：`image blocks` **`-544..608 MiB`**（`928 → 320–384 MiB`），8 GB 手机开放世界不再秒 OOM | [`work/bindless/patch_fetch1d_to_tbuf.py`](../bindless/patch_fetch1d_to_tbuf.py) + **`DM_VK_TBUF_IMG_ANY=0`** |
| **4** | **关闭误伤 RVT 的镜像覆盖驱逐** | `DM_VK_IMG_SUPERSEDE=1` 误把 `1156×1156` ↔ `4624×4624` 地形虚拟贴图（RVT）物理池判为“作废”并清零，导致远景路面发黑且不断删了重建。关闭并给足缓存上限后恢复正常。 | `boot14`：远景暗带 **100% 消失**，驱逐抖动 **`2,647 → 42`**（`0` 重建） | `DM_VK_IMG_SUPERSEDE=0` + `DM_VK_IMG_LIMIT_MB`（S23 `640`，Y900 `1024`） |
| **5** | **着色器 `shuffle_halves` 纯 SSA 提升** | `r.LocalExposure` 等 **141 个着色器 / 14,784 处**“半组数据交换”指令因为先写进临时变量，宿主正则认不出来；Turnip 驱动被迫把每条指令翻译成 **32 轮循环**，单个 compute shader 就吃掉每帧 **20+ ms**。提升为标准纯 SSA 后命中宿主快速通道。 | `boot15`：GPU 省 **`~20 ms`**（车库 `19.97 ms`，开放世界 `32.1 ms`），SoC **`-19.6°C`**（零热节流） | [`work/bindless/patch_shuffle_halves_vars.py`](../bindless/patch_shuffle_halves_vars.py)（已编入 `dmsh_vk.lib` `E0324864...`） |
| **6** | **主机回放三开关（`boot18a`）** | ① `PUSH_DELTA=1`：每次画图只推送**变了的那部分**描述符，没变的不重传；② `OQ_REUSE=2`：把 1 帧前查过的遮挡结果直接复用给同物体（**注**：严格说是“1 帧时序复用”，人眼零感知，实测 `0` doubled）；③ `AFF_REPLAY=<mask>`：把繁重的 Vulkan 命令录制线程钉在超大核上，不被小核拖慢。 | 同负载（`~2.4k` draws / `71` passes）：CPU `recording` **`25.4–26.7 → 15.82 ms/f`（`-38%..-41%`）**，`replay worker` **`32.8–33.7 → 18.3 ms/f`（`-44%`）**，描述符只写 **`25–27%`**，零画面异常 | `DM_VK_PUSH_DELTA=1` + `DM_VK_OQ_REUSE=2` + `DM_VK_AFF_REPLAY=<大核掩码>` |

---

## 3. 还没做的 3 项无损优化（今晚 Y900 与后续重点）

### 3.1 `spirv-opt -O` 离线优化 `dmsh_vk.lib`（双端无损红利，Priority 2）
- **为什么有空间**：翻译器 `dmsh_xlate` 默认带 `XLATE_DEBUG=1` 产出**未经优化的 SPIR-V**，里面充斥着冗余临时变量、死代码、未折叠常量。Swap2-Native 文档 `android/SHADERS.md:259` 指出 `spirv-opt -O` 可把体积压到约 **40%**。
- **能带来什么**：完全不改着色器语义（纯编译优化），通常能同时降低 **Adreno 寄存器压力 / 溢出**（直接减少 GPU ms）和 **PSO 首次编译耗时**。
- **本机现状与操作注意**：
  - 仓库 `tools/` 已包含 `SPIRV-Tools-opt.dll` 与 `spirv-val.exe`，**仅缺同版本官方 `spirv-opt.exe`**（不入库，需从 Vulkan SDK 或 Khronos SPIRV-Tools Releases 下载）。
  - 执行前务必**备份**现有 `dmsh_vk.lib`（`E0324864...`）。
  - 对 `work/pack/shaders/lib/<LIB_DIR>/results/*.r` 中的每个 SPIR-V 模块跑 `spirv-opt -O`，并逐个通过 `tools/spirv-val.exe --target-env vulkan1.3` 校验（失败的模块保留原版）。
  - 重新打包打标为 `v-ae007b6c56ae`，推机前**必须清空 `vk_pipelines*`** 再做 GPU p50 与画质 A/B。

### 3.2 KGSL GPU 频率保底（`DM_VK_GPU_FLOOR` / `DM_VK_ADPF_SPAN_ANY`）
- **白话原理**：手机/平板 GPU 调频器看的是“闲着的时间”。如果 CPU 录制命令时 GPU 有一小段空档，调频器会以为负载很轻而**偷降频**，结果下一帧渲染突然变慢（帧时间抖动、掉帧）。
- **怎么测**：不需要重编任何东西，实机用 `ctl.txt` 热开关即可：
  - `env DM_VK_GPU_FLOOR=100`（锁最高频率，最直观测试“GPU 是真慢还是被降频了”）
  - `env DM_VK_GPU_FLOOR_AUTO=1` + `env DM_VK_ADPF_SPAN_ANY=1`（按帧时间目标自动抬升频率）
- **代价**：不损失任何画质；唯一的代价是功耗和发热上升（13 寸 Y900 散热远强于手机，值得实测）。

### 3.3 分块提交与线程调度微调
- **`DM_VK_CHUNK_PASS`**（默认 `200`）：把一个超大渲染通道每隔 N 次 draw 提前提交给 GPU，让 **CPU 录后半段的同时 GPU 就开始画前半段**（流水线重叠）。可在 `100 / 200 / 400` 间热测 A/B。
- **`DM_YIELD_BACKOFF` / `DM_SPIN_POLL`**：减少线程等待时的空转或过度休眠，需结合 `DM_VK_STATS=1` 实测帧时间 p95。

---

## 4. 无效 / 踩坑黑名单（别浪费时间）

| 开关 / 方案 | 实测结论 |
|---|---|
| `DM_VK_JOIN`、`DM_LOCK_SPIN` | `Swap2-Native 0.2.7-beta` 的 `libnxhost.so` 中**不存在**，设了毫无作用 |
| `DM_VK_UB_DEFER=1` | 存在但对本游戏无效（UE5 每帧 `0 inline uniform updates`），无害空操作 |
| `DM_VK_DLSS` / `DM_VK_NDSR` / `DM_VK_VRS` | 游戏本身未调用 NVN2 DLSS 或 VRS，均为 no-op |
| `DM_VK_GPUPROF_DRAWS=1` | 会破坏 Adreno GMEM tiling，**严重拖慢**计时帧（排查单 pass 只用 `DM_VK_GPUPROF=300`） |
| `DM_VK_TEX_SOFT=1` | S23 `boot10b` 实测仅省 `15 MiB`（还拖慢到 `20.5 FPS`），已被 Cut #4 + 零拷贝 tbuf 完全取代 |
| `DM_MEM_FILEBACK=0` / `DM_VK_PLACE_SHADER_POOLS=1` / `DM_VK_ALIAS=placed` | Y900 `Run10` 实测进大世界加载会多占 **~2 GiB / 20k+ mmaps**，触发 Android 低内存强杀 |

---

## 5. Git 仓库文件盘点（哪些已在库里，哪些不入库）

- **已在 Git 仓库中的全部关键脚本与配置**（今晚 Y900 `git pull` 即得）：
  - 代码补丁：[`work/profile/0400DBB02626E000/patches.py`](../profile/0400DBB02626E000/patches.py)（含 Cut #1–#5）
  - 全部无损优化脚本：[`work/bindless/build_pure_tex_pool_patch.py`](../bindless/build_pure_tex_pool_patch.py)、[`work/bindless/patch_fetch1d_to_tbuf.py`](../bindless/patch_fetch1d_to_tbuf.py)、[`work/bindless/patch_shuffle_halves_vars.py`](../bindless/patch_shuffle_halves_vars.py)、[`work/bindless/patch_vk_results.py`](../bindless/patch_vk_results.py)
  - 构建与部署工具：[`tools/build_shaders_parallel.py`](../../tools/build_shaders_parallel.py)、[`work/ue5-config/build_overlay_paks.py`](../ue5-config/build_overlay_paks.py)、[`work/verify/deploy_to_phone.ps1`](../verify/deploy_to_phone.ps1)
  - 4 档独立 UE5 预设（`work/ue5-config/presets/`）及两份 Y900 环境变量模板（[`env-y900-0400DBB02626E000.txt`](../device/env-y900-0400DBB02626E000.txt)、[`env-y900-1080p60.txt`](../device/env-y900-1080p60.txt)）
  - 路线与决策文档：[`ROUTE_DECISION.md`](ROUTE_DECISION.md)、[`AGENT_HANDOFF_Y900.md`](../../AGENT_HANDOFF_Y900.md)、[`HANDOFF.md`](../../HANDOFF.md)
- **严格不入库的本地文件**（需自行拷贝或现场生成/下载）：
  - 游戏 `.nup`、`dmsh_vk.lib`（`E0324864...`）、`main.patched.bin`（`0768DF4F...`）、生成的 `.pak/.utoc/.ucas`、`spirv-opt.exe` / `spirv-val.exe` / `SPIRV-Tools-*.dll`、以及实测截图 `.png` / 日志 `.log` / 多 MB `.tsv` 符号表。

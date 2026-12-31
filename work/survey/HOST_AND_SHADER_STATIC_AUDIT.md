# Workstream 3: `vka_*` 宿主代码与 42,919 着色器全量静态审计

> **日期**：2026-12-31  
> **范围**：纯离线静态审计（无真机连接），覆盖两大部分：  
> 1. `Swap2-Native` `v0.2.7-beta` 宿主代码（基线 `173910c`）+ `work/verify/boot18a.log`（S23 8 Gen 2 开放世界 60 FPS 解锁实测，3,683 行）  
> 2. 全量 `42,919` 个 `DMVKRES1` `.r` 着色器模块静态扫描（[`work/survey/scan_shader_hotspots.py`](scan_shader_hotspots.py)，`15.9 s` 跑完 20 线程并行扫描）

---

## 执行结论（Executive Verdict）

1. **宿主端：除 `NCHUNK=32` 外，无其他固定数组/环形缓冲接近溢出，但 `NCHUNK=32` 在我们自己的 `boot18a.log` 上也已经实锤爆炸！**
   - 在 `boot18a.log` 峰值窗口（frame `9600`，`5,954` draws/f）中，`vka_exec.c:1229`（`DM_VK_CHUNK_PASS=200` 撞上 `if (g_nx >= NCHUNK) return;`）单帧制造了 **`626.1 / 694` 次 render pass 切断（90.2%！）**、**`665` 次 attachment-write barrier** 和 **`37,260` 次 encoder 调用**。
   - **今晚 Y900 务必全程保持 `DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`**；同时关注稳态下真正的第二大 pass-end 来源：**`BH_TEX`（`28.6/f`，占非 chunk 切分后 pass ends 的 ~33%）** 和 **`174–234` 个/帧全屏障（`vka_barrier`）**。
   - **`command encoder` 等待（`1.89–4.03 ms/f`）不是 `RING=8 MiB` 满**——即使每帧仅 `85–104` 次调用（`busy 0.08 ms`），仍等待 `1.89–2.36 ms`，根因是提交结束时的 `vka_enc_stop() -> vka_enc_sync()` 同步栅栏（`vka_enc.c:501-505`）等待后台线程完成 `vkQueueSubmit` / `vkAllocateCommandBuffers`。
   - **与 Mac `v0.2.8-beta` 热修复对比**：Android S23 上 **`sparse residency image2D = 0`**，未观测到 Mac 文档所称的 `3× 13328×13328` VT 物理池交错回写（`boot18a.log` 中 `uploads` 仅 `0.03–0.23 MB/f`，`13328` / `vbind` / `not joined` 均 `0` 命中）。

2. **着色器端：不存在第二个类似 `3dbb0b2e5a3c11e6`（`512` 个 spilled half-shuffle）的未修补性能黑洞！**
   - `42,919` 个 `.r` 文件全部成功解码（`bad_magic=0`, `bad_spv=0`, 仅 `5` 个已知 CS 因 `Ampere instruction 394` 未实现无模块）。
   - **本地 `results/` 中所有 `64,352` CS + `128` FS half-shuffle 已 100% 处于纯 SSA 状态（`var_half = 0`）**；全库共 `18` 个 CS 变体含 `>= 200` 个 shuffle（`5` 个 `512`-shuffle 的 LocalExposure 排列、`12` 个 `320`-shuffle、`1` 个 `256`-shuffle），在 Turnip 上全部命中 `vka_spv_shuffle_halves`。
   - 剩余 `1,971` CS + `160` FS `dyn_other` shuffle 几乎全是 `1–2` 次/shader（Ryujinx 翻译的通用 `SHFL` 带 `0x60` 子组掩码），**没有大批量溢写**。
   - **动态索引 `StorageClassFunction` 数组/矩阵 = `0` 个着色器**（Adreno `ir3` private-scratch 溢写风险极低）。
   - **`Float64` = `0` 个 CS/FS 着色器**；**`Int64` 仅 `1` 个 CS 着色器**（`f670f5d912183c89`，纯 BDA/PSB 声明，`0` 条 `i64` ALU）。
   - **最大的几个静态巨型着色器（如 `5cc48489c2d49ecb` `1,056.9 KiB`、`f5ca54b1c388d8c4` `2,202` tex ops / `96` atomics、`510e089ff973dfe9` `714.7 KiB` / `495` tex ops）均来自 `GlobalShaderArchive`（通用/光照/后处理全集）**；`spirv-opt -O` 对它们减少冗余 ALU/死代码有效，但是否实际在热路径运行仍需 Y900 `diag` / `DM_VK_GPUPROF` 实测确认。

---

## 1. `vka_*` 宿主代码静态审计（`Swap2-Native` `173910c` vs `boot18a.log`）

> 注：`Swap2-Native` HEAD `173910c` 与 `boot18a.log` 所跑 `0.2.7-beta` APK 存在小幅行号偏移，下文已逐一完成源码映射。

### 1.1 `boot18a.log` Pass-End 热点映射

| `boot18a.log` 站点 | 稳态 (`frame 11700`, `3,062` draws) | 峰值 (`frame 9600`, `5,954` draws) | `173910c` 源码位置 | 触发原因 |
|---|---:|---:|---|---|
| `vka_exec.c:1229` | `13.3/f` | **`626.1/f` (90.2%!)** | `vka_exec.c:1296` | `chunk_check()` 的 `DM_VK_CHUNK_PASS=200`；当 `g_nx >= NCHUNK (32)` 后 `chunk()` 直接 `return`（`vka_exec.c:1260`），`g_stat_draws - g_chunk_d0` 不再清零，导致后续**每一条 draw** 都切一次 render pass！ |
| `vka_draw.c:2153` | **`32.3/f`** | **`31.3/f`** | `vka_draw.c:2381` | `bar_hazard()` 在 pass 内延迟的游戏屏障触发回退结束 pass：**`BH_TEX = 28.6/f`**, `BH_WRITES = 3.7/f`, `BH_POOL = 0.0`, `BH_WALK = 0.0` |
| `vka_draw.c:369` | `14.8/f` | `9.5/f` | `vka_draw.c:377` | `vka_rp_end_covers_barrier()`（`DM_VK_BAR_DEDUP`）：游戏屏障无法留在 pass 内，以 full barrier 结束 pass |
| `vka_exec.c:2041` | `9.8/f` | `7.0/f` | `vka_exec.c:2111` | 非状态 / 非 draw 的 GPU op（`OP_DISPATCH`、`OP_COPY_*`、`OP_CLEAR_*` 等）关闭当前 pass |
| `vka_draw.c:480` | `8.8/f` | `11.0/f` | `vka_draw.c:496` | 新 `SET_RT` 目标集合与当前 open pass 不一致（`rt_same == 0`） |
| `vka_draw.c:652` | `4.6/f` | `4.8/f` | `vka_draw.c:686` | `vka_rp_prep_clear()`：对其他目标的 clear 触发结束 pass |
| `vka_exec.c:1300` | `2.0/f` | `1.9/f` | `vka_exec.c:1367` | 提交结束（`commit`）关闭 open pass |
| `vka_exec.c:1227` | `0.3/f` | `1.5/f` | `vka_exec.c:1294` | `DM_VK_CHUNK=200` 在 pass 外/切换处切分 part |
| `vka_draw.c:2151` | `0.1/f` | `0.5/f` | `vka_draw.c:2379` | `make_images()` 为首次使用纹理建图前关闭 pass |

### 1.2 `BH_TEX` (`28.6/f`) 与 `in_fb_or_alias` 源码核查

在 `vka_draw.c:1635`（`bar_hazard`）调用 `vka_tex_id_in_pass(r[i].tid)`（`vka_tex.c:4045`）时，底层 `in_fb_or_alias()`（`vka_tex.c:4027-4040`）有三条判定路径：
1. `smap_ent` 未映射或 `!e->im` → 保守返回 `1`（触发拆 pass）；
2. `im->vbind && f->vbind` → 直接返回 `1`（稀疏 residency 纹理保守假定重叠）；
3. `im->mem` 与 `f->mem` 字节区间 `[mem, mem + L.size)` 重叠 → 返回 `1`。

**结论**：S23 上 `sparse residency image2D = 0`（`boot18a.log:178,199`），且 `vbind` 仅在 `sparse_gpu()` 为真时置位（`vka_tex.c:2154`）。因此 `BH_TEX 28.6/f` 主要来自 **UE5 真实的渲染目标回采（feedback/post/decal/translucency）或同块 guest 内存别名重叠**，而非 `vbind` 误报。在**不改宿主 C 代码**的前提下，保持 `DM_VK_BAR_KEEP=1`（默认）和 `DM_VK_BAR_DEDUP=1`（默认）已是当前最佳状态；后续如要进一步压低，需要 `DM_VK_RP_SCOPE` / `vka_tex_id_in_pass` 按 subresource/mip 精细化（属于后续 `vka_*` 改代码议题）。

### 1.3 `full barriers` (`174–234/f`) 与 `command encoder` 等待分析

- **`full barriers`（`frame 11700`: `174/f`；`frame 9600`: `234/f`）**：
  - `g_rp_full`（`vka_draw.c:354`）占 `24.8–28.5/f`；
  - `vka_exec.c:1162 + 1165`（每个 submission 开头无条件 2 次 `vka_barrier`，`11.0–11.9` sub/f）占 `~22–24/f`；
  - `g_disp_settled`（`vka_draw.c:2778`）+ 必要 dispatch 屏障（`vka_draw.c:2991`）合计 `~15/f`；
  - 其余约 `~110–160/f` 来自 `vka_tex.c`（首用/重传/回写屏障，`vka_tex.c:2123,2138,2156-2164,2967-2992,3126-3161`）、`vka_tbuf.c:145/160`（每次 buffer texture 拷贝前后各 1 个 full barrier）及 `vka_exec.c:2150/2151`（`OP_CLEAR_BUF` / `OP_COPY_B2B`）。注意 `vka_gbar.c` 的窄化屏障（`29.1 compute-to-compute`, `39.7 merged`）直接调用 `N.vkCmdPipelineBarrier`，不计入 `vka_n_bar`。
  - **重要意义**：这也是为什么 **Workstream 2 里提到的 `DM_VK_JOIN`（来自 `v0.2.8-beta`）和减少 submission/upload 屏障** 在后续 Y900 确定为 CPU/submission 受限时会很值钱。
- **`command encoder` 等待 (`1.89–4.03 ms/f`)**：
  - 在 `boot18a.log:756,780`（加载/轻负载帧），encoder 仅处理 **`85–104` 次调用（`busy 0.08–0.09 ms`）**，但 replay 线程仍等待了 **`1.89–2.36 ms`（`0.3–0.4 times`）**。
  - 这**明确排除了 `RING=8 MiB` 溢出背压**；实际等待来自 `vka_enc_stop() -> vka_enc_sync()`（`vka_enc.c:501-505`）和 `part_submit` / `vkAllocateCommandBuffers`（`vka_exec.c:1264`），即主录制线程在等待编码线程执行完 `vkQueueSubmit` 等驱动侧调用。

### 1.4 固定上限（Caps）余量审计表

| 常量 / 缓冲 | 源码位置 | 上限值 | `boot18a.log` 实测峰值 / 告警 | 状态 |
|---|---|---:|---|---|
| **`NCHUNK`** | `vka_exec.c:1260` | `32` parts/sub | 窗口均值 **`37.5 parts/f`**；`vka_exec.c:1229` 爆 **`626.1/f`** | **严重触发！必设 `DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`** |
| `OQ_N` | `vka_exec.c:329` | `32,768` | `queries in flight up to 11,085 / 32,768` (`33.8%`)，`ring full = 0.0` | 安全（3× 余量） |
| `NCARRY` | `vka_exec.c:1305` | `64` | `0` 告警 | 安全 |
| `NJOIN` | `vka_mem.c:1220` | `32` | `0` 告警（`not joined` / `are joined` 均为 `0`） | 安全 |
| `RING` | `vka_enc.c:42` | `8 MiB` | `0` 次 >500ms 卡顿；轻负载也等 `2 ms` 证实非 ring 满 | 安全 |
| `rt_own CAP` | `vka_exec.c:2058` | `65,536` | `0` 告警（无 reset 日志） | 安全 |
| `MAXB` | `vka_imgmem.c:71` | `256` blocks (`8 GiB`) | 远低于上限（S23 `320–384 MiB`） | 安全 |
| `NLC` | `vka_mem.c:746` | `1,024` 哈希槽 | 仅作缓存槽（miss 回退） | 安全 |

### 1.5 Android vs Mac `v0.2.8-beta` VT 回写问题对照

`v0.2.8-beta` Hot Wheels 文档提到的 Mac 端 `3× 13328×13328` VT 物理池与 `35.8–38.8` 次/帧交错回写（`gsb_temp_dst`）：
- 在 `boot18a.log` 中：`13328`、`vbind`、`not joined`、`write-back` 告警均 **`0` 命中**；
- `texture follow` 显示 `uploads` 仅 **`0.03–0.23 MB/f`**，`mprotect calls 0.4–1.7/f`（`0.06–0.17 ms/f`）；
- `8gen2-8gb` / `y900` 的 `r.VT.PoolSizeScale` 已在 overlay 中受控，因此当前 Android 路径**未复现 Mac 端 VT 交错回写瓶颈**。若 Y900 16GB 运行原版大 VT 池并开 `DM_VK_STATS=1` 出现高 `uploads` / `write-back`，再单独对比。

---

## 2. 全量 42,919 着色器静态扫描结果

脚本：[`work/survey/scan_shader_hotspots.py`](scan_shader_hotspots.py)  
命令：`d:\playground\swap2-hotwheels\.venv\Scripts\python.exe work\survey\scan_shader_hotspots.py`  
数据：`work/pack/shaders/lib/v-56169c5a249b/results/*.r` + `work/pack/shaders/shader_map.tsv`（`36,420` `game` + `6,499` `global` = `42,919`，精确 1:1 对齐）。

### 2.1 覆盖率与体量分布（耗时 `15.9 s`）

- 文件总数：`42,919`（`bad_magic = 0`, `bad_spv = 0`, `no_mods = 5`, `err_flag = 5`）
- 按阶段（文件 / 模块数）：
  - **FS**: `23,745` 文件 / `36,352` 模块（`words`: `p50=5,333`, `p90=32,541`, `p99=74,394`, `max=182,965`）
  - **VS**: `13,897` 文件 / `13,897` 模块
  - **CS**: `5,270` 文件 / `5,484` 模块（`words`: `p50=16,064`, `p90=47,298`, `p99=105,823`, `max=270,565`）
  - **GS**: `2` 文件 / `2` 模块
- **`5` 个无模块着色器**（全部 CS，已知 Ryujinx Ampere 指令 `0x...7394` 未实现；`boot1`–`boot18a` 均未命中）：
  - `502125566f7bc691`, `82cd979b9ad7e522`, `ce559306b0d2bcf4`, `d0d51b9363dea01a`, `f0820fe33b97ee9f`

### 2.2 Subgroup 操作（`OpGroupNonUniform*` `333..366`）

- **全模块汇总**：
  - **CS**: `Shuffle = 84,685` (`1,703` sh), `Ballot = 21,982` (`1,726` sh), `QuadSwap = 12` (`4` sh)
  - **FS**: `QuadSwap = 12,617` (`2,466` sh), `Ballot = 1,318` (`286` sh), `Shuffle = 509` (`161` sh)
  - **ShuffleXor / ShuffleUp / ShuffleDown / Broadcast**：全库 **`0`**。
- **`OpGroupNonUniformShuffle (345)` 索引分类（主/最大变体）**：
  - **CS**: `direct_half = 64,352`, **`var_half = 0`**（`patch_shuffle_halves_vars.py` 已全部提升为纯 SSA！）, `const = 0`, `dyn_other = 1,971`
  - **FS**: `direct_half = 128`, **`var_half = 0`**, `const = 0`, `dyn_other = 160`
  - 注：主统计按 max-word 变体防重复计数；次要变体如 `fd810f95bb826445`（var 0: `162` shuffles vs var 4: `2` shuffles）贡献了 `84,685 - 66,323 = 18,362` 次 shuffle，故额外做了**全 CS 变体扫描（`>= 200` shuffles）**，结果共 **`18` 个 CS 变体**：
    - `512` shuffles（**5 个**，约 `105–108K` words，LocalExposure 排列）：`f981198d2a7454e2`, `e375e5522213ab46`, **`3dbb0b2e5a3c11e6`**, `3a97b594af152221`, `10f16a352dde2af4`
    - `320` shuffles（**12 个**，约 `29.5–30.1K` words）：`f79cd65d1919de1e`, `f02cc9b98f6f6bac`, `b1e813853ec06770`, `b1c90ff61c276e83`, `a56ea586e593f795`, `5e8080b99f35842e`, `5d6930f11229e9cd`, `4985759638448000`, `457c2bfd55ccef62`, `2f3558cd4299d581`, `14515d53561aa817`, `00e0f19a576fa366`
    - `256` shuffles（**1 个**，`25.2K` words）：`9f689e3245527cba`
  - **关键提醒**：`Swap2-Native` 的 `vka_spv_shuffle_halves`（`vka_shader.c:434`）默认**仅在 `VK_DRIVER_ID_MESA_TURNIP` 开启**（Qualcomm 闭源驱动原生支持任意 shuffle，无需改写）。
- **剩余 `dyn_other` shuffle（`1,971` CS / `160` FS）抽样核查**：
  - 典型如 `ff5ad330386dc837`、`5cc48489c2d49ecb`、`05fea8f279b83c1f`、`f5ca54b1c388d8c4`：均为 `1–2` 次/shader，索引形式为 `bitcast(or(and(SubgroupLocalInvocationId, 0x60), ...))`，系 Ryujinx 翻译 Ampere `SHFL` 的通用 32-lane clamp 模式，并非类似 `3dbb0b2e5a3c11e6` 的 `512` 次循环轰炸。

### 2.3 动态索引 `StorageClassFunction` 数组与 64-bit 类型

- **动态索引 `StorageClassFunction` 数组/矩阵**：**`0` 个着色器**（对 7 个巨型代表着色器二次复查 `fn_arr=0, fn_mat=0`，确认 Ryujinx 未将局部数组落入 `Function` 数组）。
- **`OpTypeFloat 64`**：CS/FS 均为 **`0`**。
- **`OpTypeInt 64`**：FS **`0`**；CS 仅 **`1` 个着色器**（`f670f5d912183c89`, var 0, `21,240` words），仅用于 `PhysicalStorageBuffer`/指针声明，**`0` 条 64-bit ALU 指令**。

### 2.4 最重 Compute 着色器 Top-30（按 SPIR-V words，`3dbb0b2e5a3c11e6` 排第 `#56`）

| # | Key | Tag | Words | KiB | Loops | Tex | Atom | Bar | Shfl |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `5cc48489c2d49ecb` | global | 270,565 | 1,056.9 | 0 | 72 | 1 | 0 | 1 |
| 2 | `05fea8f279b83c1f` | global | 190,967 | 746.0 | 0 | 3 | 1 | 3 | 1 |
| 3 | `039e86137fda03dd` | global | 188,260 | 735.4 | 32 | 180 | 0 | 0 | 0 |
| 4 | `21f35d0e314562c0` | global | 188,014 | 734.4 | 32 | 181 | 0 | 0 | 0 |
| 5 | `ca5f3d2949ff9534` | global | 187,380 | 732.0 | 32 | 180 | 0 | 0 | 0 |
| 6 | `cffb39866278b622` | global | 186,867 | 729.9 | 32 | 180 | 0 | 0 | 0 |
| 7 | `371c012f588190aa` | global | 186,843 | 729.9 | 32 | 179 | 0 | 0 | 0 |
| 8 | `cc262c01015b998a` | global | 186,099 | 726.9 | 32 | 179 | 0 | 0 | 0 |
| 9 | `43a4a8895d50d1fe` | global | 185,968 | 726.4 | 32 | 181 | 0 | 0 | 0 |
| 10 | `9e4d6cca8cec0ada` | global | 184,518 | 720.8 | 32 | 180 | 0 | 0 | 0 |
| 11 | `de75a3a2a97c8693` | global | 172,290 | 673.0 | 32 | 116 | 0 | 0 | 0 |
| 12 | `42b2b09f1291ec6e` | global | 171,849 | 671.3 | 32 | 115 | 0 | 0 | 0 |
| 13 | `0b533b1ae1fed716` | global | 170,528 | 666.1 | 32 | 116 | 0 | 0 | 0 |
| 14 | `11aa34bcb03372bc` | global | 169,636 | 662.6 | 32 | 116 | 0 | 0 | 0 |
| 15 | `d189ad16ac7b0e12` | global | 169,365 | 661.6 | 32 | 117 | 0 | 0 | 0 |
| 16 | `45a6387b7de67da3` | global | 167,756 | 655.3 | 32 | 117 | 0 | 0 | 0 |
| 17 | `bac4d1d4f915b364` | global | 166,575 | 650.7 | 32 | 115 | 0 | 0 | 0 |
| 18 | `d642c5e4f1115343` | global | 165,357 | 645.9 | 32 | 116 | 0 | 0 | 0 |
| 19 | `426a5ac0a863a660` | global | 164,900 | 644.1 | 15 | 220 | 7 | 0 | 1 |
| 20 | `d1e6724f00202677` | global | 164,234 | 641.5 | 15 | 219 | 7 | 0 | 1 |
| 21 | **`f5ca54b1c388d8c4`** | global | 160,332 | 626.3 | 15 | **2,202** | **96** | 0 | 1 |
| 22 | `50a13307e88ea200` | global | 160,013 | 625.1 | 0 | 82 | 0 | 0 | 0 |
| 23 | `abf01fa30b28a49f` | global | 153,776 | 600.7 | 13 | 32 | 0 | 0 | 0 |
| 24 | `91fca2bab6a54c6b` | global | 153,493 | 599.6 | 13 | 33 | 0 | 0 | 0 |
| 25 | `2c987cef7db218d8` | global | 152,693 | 596.5 | 12 | 33 | 0 | 0 | 0 |
| 26 | `497bb24633db7751` | global | 152,670 | 596.4 | 12 | 31 | 0 | 0 | 0 |
| 27 | `da6a69cfd1ea7a83` | global | 146,829 | 573.6 | 14 | 205 | 7 | 0 | 1 |
| 28 | `c06e43e763261eb3` | global | 146,683 | 573.0 | 10 | 32 | 0 | 0 | 0 |
| 29 | `6c4257485d95ff14` | global | 146,058 | 570.5 | 9 | 31 | 0 | 0 | 0 |
| 30 | `38befd511d920635` | global | 145,962 | 570.2 | 14 | 204 | 7 | 0 | 1 |

> 全部 Top-30 CS 均来自 `global`（`ShaderArchive-Global`），且 `dynFn = i64 = f64 = 0`。其中 `#21 f5ca54b1c388d8c4`（`2,202` 纹理指令 + `96` 原子）与 `#1 5cc48489c2d49ecb`（`1,056.9 KiB`）是体积/访存极端值，但**未在现有 `boot18a.log` 出现**；如果 Y900 `DM_VK_GPUPROF` 捕获到这些 key，应重点看是否可用 `spirv-opt -O` 或 UE5 CVar 裁剪。

### 2.5 最重 Fragment 着色器 Top-30（按 SPIR-V words）

| # | Key | Tag | Words | KiB | Loops | Tex |
|---:|---|---|---:|---:|---:|---:|
| 1 | **`510e089ff973dfe9`** | global | **182,965** | **714.7** | 2 | **495** |
| 2–5 | `d7890a4c237b4a66` 等 4 个 | game | 94,970 | 371.0 | 5 | 58 |
| 6–9 | `fabcdc26843bf1e5` 等 4 个 | game | 94,938 | 370.9 | 5 | 58 |
| 10–13 | `e8c2317462f97f3e` 等 4 个 | game | 90,975 | 355.4 | 4 | 56 |
| 14–17 | `d3440e5b0c57a841` 等 4 个 | game | 90,891 | 355.0 | 4 | 56 |
| 18–21 | `f748b8f3eafaedbd` 等 4 个 | game | 90,711 | 354.3 | 4 | 56 |
| 22–25 | `f4c73b7c301bf8ad` 等 4 个 | game | 90,401 | 353.1 | 5 | 57 |
| 26–29 | `c2c60ba2683d4341` 等 4 个 | game | 90,285 | 352.7 | 5 | 57 |
| 30 | `eacdb5d9a27171bd` | game | 90,215 | 352.4 | 4 | 56 |

> `atom = bar = shfl = dynFn = i64 = f64 = 0`。除 `#1 510e089ff973dfe9`（`global`）外，#2–#30 是高度同质的 `game` 材质排列（每组 4 个几乎完全相同，约 `352–371 KiB`，`56–58` 纹理采样）。

---

## 3. 针对 Y900（Adreno 830）与 S23（Adreno 740）的优先级排序

| 优先级 | 事项 | 依据 | 预期收益 / 适用端 |
|---|---|---|---|
| **P0** | **全程保留 `DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`** | `boot18a.log` 峰值帧证实 `NCHUNK=32` 爆炸造成 `626.1/f` 额外拆 pass 与 `37,260` encoder 调用 | 消除假性 render-pass 爆炸（Y900 & S23 通用） |
| **P1** | **今晚 Y900 先跑 `diag`，定位重负载是 CPU/submission、GPU 还是热降频** | 着色器静态端已无第二个 `3dbb0b2e5a3c11e6` 级别黑洞；`vka_*` 端仍有 `174/f` full barriers 与 `28.6/f` `BH_TEX` 拆 pass | 决定后续该追 `DM_VK_JOIN`（CPU/提交侧）还是分辨率/CVar（GPU 侧） |
| **P2** | **如确认用 `spirv-opt -O` 优化后的 `dmsh_vk.lib`（`468 MB`），在 Y900 做 1 次 A/B** | Top-30 `global` CS（`570–1,057 KiB`）与 `game` FS（`352–371 KiB`）均为 Ryujinx 直译大体积 SPIR-V，`spirv-opt -O` 可消冗余与寄存器压力，但对 `vka_exec` 屏障无效 | 仅当 GPU shader-bound 时有显著收益；注意确保保留 `patch_shuffle_halves_vars.py` SSA 效果 |
| **P3** | **（未来 PC 迁移 `v0.2.8-beta` 时）优先评估 `DM_VK_JOIN` + `hle_uemalloc` 提速** | 静态核查 `BH_TEX=28.6/f` + `full barriers=174/f` + `encoder sync ~2 ms/f` 说明回放提交开销仍可进一步压缩 | 参见 [`V028_UPGRADE_AUDIT.md`](V028_UPGRADE_AUDIT.md)；今晚 Y900 **WAIT** |

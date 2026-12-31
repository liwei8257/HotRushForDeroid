# Workstream 2 — `Swap2-Native v0.2.8-beta` vs `v0.2.7-beta` 静态审计与升级评估

> **审计日期**：2026-12-31（直接对比 `mamcjr/Swap2-Native` GitHub `v0.2.7-beta...v0.2.8-beta`：`78` commits / `300` files，目标 commit `9052d8b83d3ae2c271edfcc20ec058c2002b4ca1`）
> **复现脚本**：[`work/survey/audit_v028_diff.py`](audit_v028_diff.py)
> **一句话结论**：**`WAIT`（今晚不要在 Y900 上直接点更新）→ 等今晚拿到 `diag` 体检数据后，再在 PC 端按清单受控迁移。** `v0.2.8-beta` 带来非常值得拿的性能/体验升级（`DM_VK_JOIN` 合批 draw、`339e4265` UE 分配器加速、`shuffle_lds`、管线预热屏、OOM 提交重试），但**并未修复** `NCHUNK=32` 爆炸 Bug 和我们针对《风火轮》打的 6 项专属补丁；直更会立即废掉现有 `468 MB` `spirv-opt -O` 着色器库与 `main.patched.bin`。

---

## 1. 关键核验矩阵（源码级逐项对账）

| 关注点 | `v0.2.8-beta` 现状（源码实证） | 对我们的影响 |
|---|---|---|
| **`NCHUNK=32` Render Pass 爆炸** | **未修复！** `vka_exec.c:37` 仍为 `enum { NCHUNK = 32 };`，`g_chunk_d0` 仅在 `:1171` / `:1285` 更新 | 就算升到 `0.2.8-beta`，**仍必须保留 `DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`** |
| **内置《风火轮》profile** | **已新增** `dm/games/0400DBB02626E000/`（**仅 Mac/iOS 验证，无 `patches.py`！**） | 给了 3 个上游精确 CVar 地址：`t.MaxFPS` `0xbe5d8a8`、`rhi.SyncInterval` `0xbd08b10`、`r.Streaming.PoolSize` `0xbe54b60`；但 `mem_alias=0x118000000` 在 Android 开放世界加载（`+5.51 GB`）会不够，且**缺我们的 Cuts #2/#3/#4/#5/#6** |
| **`DM_VK_JOIN`（合批 draw）** | **新增**（`55949b3a`，`vka_draw.c:2222`，默认 `0`，`DM_VK_JOIN_MIN=8`，`=2` 仅统计） | 把仅顶点 UBO 偏移不同的连续直绘 indexed draws 合并为单次 instanced indirect draw；Ocarina 实测 `424–522 / 1,844–2,054` draws 可合并，在《风火轮》`3,611–6,803` draws 场景下**有很高潜力降低 CPU 录制与 `105°C` CPU 发热** |
| **UE 分配器加速 (`339e4265`)** | **新增**（`hle_uemalloc.c`：64 KiB span 对齐 + 每线程释放块 FIFO 隔离环，每线程上限 `608 KiB`） | 减少频繁 `malloc/scudo` 往返（UE5 CPU 热点常见来源）；**与 Cut #1 兼容**（`ue_malloc.py` 仍在 `0x13570` 切 `FMallocBinned3` ctor，保留 `0x1356c`/`0xac640`/`0xac654` 尾初始化即可） |
| **`vka_mipcopy.h` BC mip copy** | **未修复！** `vka_mipcopy.h:63` 仍拒绝 `bw != 1 \|\| bh != 1` | **必须继续保留 Cut #3**（`CopySharedMips` CPU-tail-copy cave，否则 3D 彩虹块复发） |
| **`hle_fs.c` `GetCacheStorageMax`** | **未修复！**（`0` 命中） | **必须继续保留 Cut #2**（PLT stub，否则启动即崩） |
| **Cut #4 纯纹理池 / Cut #5 / Cut #6** | 游戏专属，上游均无 | **必须继续保留** `patches.py` 全部 24 处 cuts |
| **着色器链与 ABI** | `DMSH_CHAIN`: `6ea0b915c664 → 2052db03ae42`；`DMSH_VK_CHAIN`: `ae007b6c56ae → 9a3aedfd1cf0` | **与 `0.2.7-beta` 完全不兼容**；直更会让 Y900 上已生成的 `468 MB` `spirv-opt -O` `dmsh_vk.lib` 报版本不匹配失效 |
| **我们的 5 项着色器修补是否已入上游？** | `vk_android_spv.py` 已含 `shuffle_lds`（`7` 处，但仅 level-0 subgroup-uniform compute）、`bd978103` guarded bindless、RZ vector stores、`4c77c62d` pixel shuffle lane 保护；但 **`DIM_UINT` = `0`、`UNIFORM_TEXEL_BUFFER` = `0`、`BF_FETCH1D` = `0`、`shuffle_halves` = `0`** | 迁到 `0.2.8-beta` 时，**仍需**在 PC 上重跑我们的 [`patch_vk_results.py`](../bindless/patch_vk_results.py)、[`patch_fetch1d_to_tbuf.py`](../bindless/patch_fetch1d_to_tbuf.py)（`-544..608 MiB`）、[`patch_shuffle_halves_vars.py`](../bindless/patch_shuffle_halves_vars.py) 及 `spirv-opt -O` |
| **其他 Android 实用改进** | 管线预热屏（`d83a5247`/`7eceef4a`/`d2492fb2`）、OOM `vkQueueSubmit` 重试 3 次（`vka_dev.c:825`）、Qualcomm 891.17 Direct mapping 双份内存修复、池分段增长（`951a6eea`）、图像 format-list 重建修复（`0d0474cb`）、电影/手势/NVN 队列计数修复（`eec4e0d3`） | 全部属于正向稳定性和首帧卡顿改善 |
| **推荐驱动** | Release Notes 仍明确推荐 Adreno 830 使用 **`Swap2-Turnip v0.2.0`** | 无需为 `0.2.8-beta` 强换驱动 |

---

## 2. 上游 Mac 实测给我们的额外参考

`v0.2.8-beta` 的 `dm/games/0400DBB02626E000/README.md` 记录了 Apple M6 (`16 GB`, `1920×1080`) 数据：
- `t.MaxFPS=60` + `rhi.SyncInterval=1` 稳定锁 **`59.8–59.9 FPS`**（GPU `7.10–7.45 ms`）。
- 重点踩坑：**Hot Wheels City 加载时会向 3 个 `13328×13328`（`175.7 MB`）Virtual Texture 物理池交错回写瓦片**，每帧约 `35.8–38.8` 个 VT 瓦片；Mac 端做了 `gsb_temp_dst` 范围去重与按带切分后，60 FPS 驾驶从 `45.4` 拉回 `59.5–60.0 FPS`。**值得在今晚 Y900 `diag` 和 Workstream 3 里同步留意 Android 的 VT / 上传批处理耗时！**

---

## 3. 决策与后续 PC 端迁移清单

### 结论：**`WAIT` on Y900 tonight；PC 端按需迁移**
- **今晚 Y900**：**严禁点击 App 内更新 `v0.2.8-beta`**！继续在 `0.2.7-beta` + `468 MB` `spirv-opt -O` 库上跑完 `y900_quick_deploy.ps1` 的 `diag` / `gmem` / `oq0` / `lean` / `720p60-fsr1`，先拿到干净的 `NCHUNK=32` 修复后基线与 `GPU Top-5` + `top -H`。
- **何时启动迁移**：若今晚 `diag` 证实 **`top -H` 里 replay / 游戏主线程 CPU 热点依然吃重**（需要 `DM_VK_JOIN=1` + `339e4265` 分配器加速来降温提 Low 帧），则在 PC 端执行以下无损迁移：
  1. 下载 `swap2-native-0.2.8-beta.apk` 及源码，提取配套 `assets/pack/tools.zip`（**切勿混用 `0.2.7-beta` 工具**）。
  2. 保持外部 profile `0400DBB02626E000/game.tsv` 的 **`mem_reserve=0x550000000` / `mem_alias=0x400000000` / `app_pool=0x240000000`**（勿抄上游 Mac 的 `0x118000000`！），保留全部 **24 cuts `patches.py`**。
  3. 仅对 `9a3aedfd1cf0` 重建/迁移着色器库：先验证哪些本地修补仍需要（`patch_vk_results.py`、`patch_fetch1d_to_tbuf.py`、`patch_shuffle_halves_vars.py`），再跑 `spirv-opt -O` + 全量 `spirv-val`。
  4. 环境变量保留 **`DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`**，新增 A/B **`DM_VK_JOIN=2` → `=1`**。
